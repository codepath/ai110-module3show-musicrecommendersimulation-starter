from src.guardrails import validate_k, validate_prefs
from src.recommender import load_songs

SONGS = load_songs("data/songs.csv")


def test_valid_prefs_pass_through_without_warnings():
    raw = {"genre": "pop", "mood": "happy", "energy": 0.8, "likes_acoustic": False}
    prefs, warnings = validate_prefs(raw, SONGS)
    assert prefs == raw
    assert warnings == []


def test_energy_is_clamped_with_a_warning():
    prefs, warnings = validate_prefs({"energy": 5}, SONGS)
    assert prefs["energy"] == 1.0
    assert any("outside 0 to 1" in warning for warning in warnings)

    prefs, _ = validate_prefs({"energy": -2}, SONGS)
    assert prefs["energy"] == 0.0


def test_unusable_energy_is_dropped():
    for bad in ("loud", float("nan"), True, [0.5]):
        prefs, warnings = validate_prefs({"genre": "pop", "energy": bad}, SONGS)
        assert prefs["energy"] is None
        assert warnings


def test_genre_is_normalised_aliased_and_spell_corrected():
    assert validate_prefs({"genre": "  POP "}, SONGS)[0]["genre"] == "pop"
    assert validate_prefs({"genre": "Hip-Hop"}, SONGS)[0]["genre"] == "hip hop"
    prefs, warnings = validate_prefs({"genre": "synthwav"}, SONGS)
    assert prefs["genre"] == "synthwave"
    assert "Read genre" in warnings[0]


def test_unknown_genre_is_kept_but_flagged():
    prefs, warnings = validate_prefs({"genre": "polka", "mood": "happy"}, SONGS)
    assert prefs["genre"] == "polka"
    assert any("No 'polka' songs" in warning for warning in warnings)


def test_garbage_input_becomes_an_empty_profile():
    for garbage in (None, "DROP TABLE songs", 42, {"genre": 42, "mood": ["happy"]}):
        prefs, warnings = validate_prefs(garbage, SONGS)
        assert prefs == {"genre": None, "mood": None, "energy": None, "likes_acoustic": None}
        assert any("No preferences detected" in warning for warning in warnings)


def test_k_is_kept_in_range():
    assert validate_k(5, 30) == (5, [])
    assert validate_k(0, 30)[0] == 1
    assert validate_k(999, 30)[0] == 20
    assert validate_k(10, 3)[0] == 3
    assert validate_k("many", 30)[0] == 5
