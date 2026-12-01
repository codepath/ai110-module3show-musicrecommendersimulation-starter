import pytest

from src.recommender import (
    DEFAULT_WEIGHTS,
    confidence_label,
    load_songs,
    max_score,
    recommend_songs,
    score_song,
)


def make_song(id, genre="pop", mood="happy", energy=0.8, artist="A", acousticness=0.2):
    return {
        "id": id, "title": f"Song {id}", "artist": artist, "genre": genre, "mood": mood,
        "energy": energy, "tempo_bpm": 120.0, "valence": 0.5, "danceability": 0.5,
        "acousticness": acousticness,
    }


def test_load_songs_converts_numbers():
    songs = load_songs("data/songs.csv")
    assert len(songs) == 30
    assert isinstance(songs[0]["id"], int)
    assert isinstance(songs[0]["energy"], float)
    assert len({song["id"] for song in songs}) == len(songs)


def test_perfect_match_earns_the_maximum_score():
    prefs = {"genre": "pop", "mood": "happy", "energy": 0.8, "likes_acoustic": True}
    score, reasons = score_song(prefs, make_song(1, acousticness=1.0))
    assert score == pytest.approx(max_score(prefs))
    assert score == pytest.approx(sum(DEFAULT_WEIGHTS.values()))
    assert len(reasons) == 4


def test_related_genre_earns_half_credit():
    exact, _ = score_song({"genre": "pop"}, make_song(1, genre="pop"))
    related, _ = score_song({"genre": "pop"}, make_song(2, genre="indie pop"))
    other, _ = score_song({"genre": "pop"}, make_song(3, genre="jazz"))
    assert (exact, related, other) == (2.0, 1.0, 0.0)


def test_unspecified_preferences_do_not_count():
    prefs = {"genre": None, "mood": None, "energy": 0.5, "likes_acoustic": None}
    assert max_score(prefs) == DEFAULT_WEIGHTS["energy"]
    score, reasons = score_song(prefs, make_song(1, energy=0.5))
    assert score == pytest.approx(2.0)
    assert len(reasons) == 1


def test_closer_energy_scores_higher():
    near, _ = score_song({"energy": 0.8}, make_song(1, energy=0.75))
    far, _ = score_song({"energy": 0.8}, make_song(2, energy=0.2))
    assert near > far


def test_custom_weights_change_the_ranking():
    songs = [make_song(1, genre="pop", mood="sad"), make_song(2, genre="jazz", mood="happy")]
    prefs = {"genre": "pop", "mood": "happy"}
    assert recommend_songs(prefs, songs, k=1)[0][0]["id"] == 1
    mood_first = {"genre": 0.5, "mood": 3.0}
    assert recommend_songs(prefs, songs, k=1, weights=mood_first)[0][0]["id"] == 2


def test_results_are_sorted_and_ties_break_by_id():
    songs = [make_song(3), make_song(1), make_song(2, genre="jazz")]
    results = recommend_songs({"genre": "pop"}, songs, k=3)
    assert [song["id"] for song, _, _ in results] == [1, 3, 2]
    scores = [score for _, score, _ in results]
    assert scores == sorted(scores, reverse=True)


def test_k_of_zero_returns_nothing_and_duplicates_are_dropped():
    songs = [make_song(1), make_song(1), make_song(2)]
    assert recommend_songs({"genre": "pop"}, songs, k=0) == []
    assert len(recommend_songs({"genre": "pop"}, songs, k=5)) == 2


def test_diversity_spreads_artists():
    songs = [
        make_song(1, artist="A", energy=0.80),
        make_song(2, artist="A", energy=0.79),
        make_song(3, artist="B", energy=0.70, genre="rock"),
    ]
    prefs = {"energy": 0.8}
    plain = [song["id"] for song, _, _ in recommend_songs(prefs, songs, k=2)]
    diverse = [song["id"] for song, _, _ in recommend_songs(prefs, songs, k=2, diversity=1.0)]
    assert plain == [1, 2]
    assert diverse == [1, 3]


def test_confidence_labels():
    assert confidence_label(5.0, 5.5) == "High"
    assert confidence_label(3.0, 5.5) == "Medium"
    assert confidence_label(1.0, 5.5) == "Low"
    assert confidence_label(0.0, 0.0) == "Low"
