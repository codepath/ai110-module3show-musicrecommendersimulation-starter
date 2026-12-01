import json
import sys
from types import SimpleNamespace

import anthropic

from src import parser
from src.parser import parse_request, parse_with_keywords
from src.pipeline import run
from src.recommender import load_songs

SONGS = load_songs("data/songs.csv")
GENRES = sorted({song["genre"] for song in SONGS})
MOODS = sorted({song["mood"] for song in SONGS})


def fake_client(payload, stop_reason="end_turn"):
    """Stands in for anthropic.Anthropic and records the request it was sent."""
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        block = SimpleNamespace(type="text", text=json.dumps(payload))
        return SimpleNamespace(stop_reason=stop_reason, content=[block])

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    return (lambda **_: client), calls


def test_keyword_parser_reads_genre_mood_energy_and_acoustic():
    parsed = parse_with_keywords("Sad acoustic folk songs", GENRES)
    assert parsed == {"genre": "folk", "mood": "sad", "energy": None, "likes_acoustic": True}

    parsed = parse_with_keywords("intense metal for the gym", GENRES)
    assert (parsed["genre"], parsed["mood"], parsed["energy"]) == ("metal", "intense", 0.9)


def test_keyword_parser_prefers_the_longest_genre_and_maps_aliases():
    assert parse_with_keywords("some indie pop please", GENRES)["genre"] == "indie pop"
    assert parse_with_keywords("old school rap", GENRES)["genre"] == "hip hop"


def test_keyword_parser_skips_negated_words():
    parsed = parse_with_keywords("not too slow, not sad, something happy", GENRES)
    assert parsed["mood"] == "happy"
    assert parsed["energy"] is None
    assert parse_with_keywords("pop but not acoustic", GENRES)["likes_acoustic"] is False


def test_claude_path_is_used_when_it_works(monkeypatch):
    payload = {"genre": "jazz", "mood": "relaxed", "energy": 0.3, "likes_acoustic": True}
    factory, calls = fake_client(payload)
    monkeypatch.setattr(anthropic, "Anthropic", factory)

    parsed = parse_request("something for a slow Sunday", GENRES, MOODS)

    assert parsed.source == "claude"
    assert parsed.prefs == payload
    assert calls[0]["model"] == parser.MODEL
    assert calls[0]["messages"] == [{"role": "user", "content": "something for a slow Sunday"}]
    assert calls[0]["output_config"]["format"]["type"] == "json_schema"


def test_falls_back_to_keywords_without_credentials(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", "/nonexistent")

    def no_credentials(**_):
        raise TypeError("Could not resolve authentication method")

    monkeypatch.setattr(anthropic, "Anthropic", no_credentials)
    parsed = parse_request("chill lofi beats", GENRES, MOODS)
    assert parsed.source == "keywords"
    assert parsed.prefs["genre"] == "lofi"
    assert "credentials" in parsed.notes[0]


def test_falls_back_when_claude_refuses_or_is_cut_off(monkeypatch):
    factory, _ = fake_client({}, stop_reason="refusal")
    monkeypatch.setattr(anthropic, "Anthropic", factory)
    parsed = parse_request("upbeat pop", GENRES, MOODS)
    assert parsed.source == "keywords"
    assert parsed.prefs["genre"] == "pop"
    assert "refusal" in parsed.notes[0]


def test_falls_back_when_the_sdk_is_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)
    parsed = parse_request("upbeat pop", GENRES, MOODS)
    assert parsed.source == "keywords"
    assert "not installed" in parsed.notes[0]


def test_model_output_still_goes_through_guardrails(monkeypatch):
    factory, _ = fake_client({"genre": "Polka", "mood": "happy", "energy": 7, "likes_acoustic": None})
    monkeypatch.setattr(anthropic, "Anthropic", factory)

    result = run("polka party", SONGS, log=False)

    assert result.source == "claude"
    assert result.prefs["energy"] == 1.0
    assert len(result.warnings) == 2
    assert len(result.recommendations) == 5


def test_pipeline_end_to_end_with_text(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = run("intense metal for the gym", SONGS, k=3, use_llm=False)

    assert result.source == "keywords"
    assert result.recommendations[0].song["title"] == "Iron Tide"
    assert result.recommendations[0].confidence == "High"
    assert len(result.recommendations) == 3

    logged = json.loads((tmp_path / "logs" / "recommendations.jsonl").read_text())
    assert logged["request"] == "intense metal for the gym"
    assert logged["results"][0]["title"] == "Iron Tide"


def test_pipeline_accepts_a_manual_profile_and_bad_k():
    result = run({"genre": "pop", "mood": "happy", "energy": 0.8}, SONGS, k=0, log=False)
    assert result.source == "manual"
    assert len(result.recommendations) == 1
    assert any("showing 1" in warning for warning in result.warnings)

    scores = [rec.score for rec in run({"genre": "pop"}, SONGS, k=10, log=False).recommendations]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= rec.score <= rec.best_possible for rec in run({"genre": "pop", "energy": 0.5}, SONGS, log=False).recommendations)
