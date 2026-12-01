"""
Content-based music recommender: loading, scoring, ranking, and explanations.

Every song is scored against a taste profile one feature at a time, so each
recommendation can show exactly where its points came from.
"""

import csv
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Tuple

# Points each feature can contribute. A feature the user did not specify
# contributes nothing and is left out of the maximum possible score.
DEFAULT_WEIGHTS: Dict[str, float] = {
    "genre": 2.0,
    "mood": 1.5,
    "energy": 2.0,
    "acoustic": 1.0,
}

NUMERIC_FIELDS = ("energy", "tempo_bpm", "valence", "danceability", "acousticness")

# (feature, points earned, human readable reason)
Breakdown = List[Tuple[str, float, str]]


@dataclass
class Song:
    """
    Represents a song and its attributes.
    Required by tests/test_recommender.py
    """
    id: int
    title: str
    artist: str
    genre: str
    mood: str
    energy: float
    tempo_bpm: float
    valence: float
    danceability: float
    acousticness: float


@dataclass
class UserProfile:
    """
    Represents a user's taste preferences.
    Required by tests/test_recommender.py
    """
    favorite_genre: str
    favorite_mood: str
    target_energy: float
    likes_acoustic: bool


def load_songs(csv_path: str) -> List[Dict]:
    """
    Loads songs from a CSV file.
    Required by src/main.py
    """
    songs = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["id"] = int(row["id"])
            for field in NUMERIC_FIELDS:
                row[field] = float(row[field])
            songs.append(row)
    return songs


def score_breakdown(
    user_prefs: Dict, song: Dict, weights: Optional[Dict[str, float]] = None
) -> Breakdown:
    """Scores one song feature by feature. Unspecified preferences are skipped."""
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    rows: Breakdown = []

    genre = user_prefs.get("genre")
    if genre:
        if song["genre"] == genre:
            rows.append(("genre", w["genre"], f"genre match ({genre})"))
        elif set(song["genre"].split()) & set(genre.split()):
            rows.append(("genre", w["genre"] / 2, f"related genre ({song['genre']})"))
        else:
            rows.append(("genre", 0.0, f"different genre ({song['genre']})"))

    mood = user_prefs.get("mood")
    if mood:
        if song["mood"] == mood:
            rows.append(("mood", w["mood"], f"mood match ({mood})"))
        else:
            rows.append(("mood", 0.0, f"different mood ({song['mood']})"))

    energy = user_prefs.get("energy")
    if energy is not None:
        closeness = 1 - abs(song["energy"] - energy)
        rows.append((
            "energy",
            w["energy"] * closeness,
            f"energy {song['energy']:.2f} vs target {energy:.2f}",
        ))

    likes_acoustic = user_prefs.get("likes_acoustic")
    if likes_acoustic is not None:
        fit = song["acousticness"] if likes_acoustic else 1 - song["acousticness"]
        wanted = "acoustic" if likes_acoustic else "non-acoustic"
        rows.append((
            "acoustic",
            w["acoustic"] * fit,
            f"{wanted} fit (acousticness {song['acousticness']:.2f})",
        ))

    return rows


def max_score(user_prefs: Dict, weights: Optional[Dict[str, float]] = None) -> float:
    """The best score any song could earn for the preferences that were given."""
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    specified = {
        "genre": bool(user_prefs.get("genre")),
        "mood": bool(user_prefs.get("mood")),
        "energy": user_prefs.get("energy") is not None,
        "acoustic": user_prefs.get("likes_acoustic") is not None,
    }
    return sum(w[feature] for feature, given in specified.items() if given)


def confidence_label(score: float, best_possible: float) -> str:
    """Turns a score into High / Medium / Low relative to the best possible score."""
    if best_possible <= 0:
        return "Low"
    ratio = score / best_possible
    if ratio >= 0.75:
        return "High"
    if ratio >= 0.5:
        return "Medium"
    return "Low"


def score_song(
    user_prefs: Dict, song: Dict, weights: Optional[Dict[str, float]] = None
) -> Tuple[float, List[str]]:
    """
    Scores a single song against user preferences.
    Required by recommend_songs() and src/main.py
    """
    rows = score_breakdown(user_prefs, song, weights)
    score = sum(points for _, points, _ in rows)
    reasons = [f"{reason} (+{points:.2f})" for _, points, reason in rows if points > 0]
    return score, reasons


def _rerank_for_diversity(
    ranked: List[Tuple[Dict, float, str]], k: int, diversity: float
) -> List[Tuple[Dict, float, str]]:
    """Greedy re-rank: each pick is penalised for repeating an artist or genre already chosen."""
    picked: List[Tuple[Dict, float, str]] = []
    pool = list(ranked)
    while pool and len(picked) < k:
        def adjusted(item: Tuple[Dict, float, str]) -> float:
            song, score, _ = item
            repeats = sum(
                (chosen["artist"] == song["artist"]) + 0.5 * (chosen["genre"] == song["genre"])
                for chosen, _, _ in picked
            )
            return score - diversity * repeats

        # max() keeps the first of equal items, so ties fall back to the base ranking
        best = max(pool, key=adjusted)
        pool.remove(best)
        picked.append(best)
    return picked


def recommend_songs(
    user_prefs: Dict,
    songs: List[Dict],
    k: int = 5,
    weights: Optional[Dict[str, float]] = None,
    diversity: float = 0.0,
) -> List[Tuple[Dict, float, str]]:
    """
    Functional implementation of the recommendation logic.
    Required by src/main.py
    """
    if k <= 0:
        return []

    scored = []
    seen_ids = set()
    for song in songs:
        if song["id"] in seen_ids:  # never recommend the same song twice
            continue
        seen_ids.add(song["id"])
        score, reasons = score_song(user_prefs, song, weights)
        explanation = "; ".join(reasons) or "no strong match, closest available"
        scored.append((song, score, explanation))

    # Highest score first; id breaks ties so results are deterministic
    scored.sort(key=lambda item: (-item[1], item[0]["id"]))

    if diversity > 0:
        return _rerank_for_diversity(scored, k, diversity)
    return scored[:k]


def _profile_to_prefs(user: UserProfile) -> Dict:
    return {
        "genre": user.favorite_genre,
        "mood": user.favorite_mood,
        "energy": user.target_energy,
        "likes_acoustic": user.likes_acoustic,
    }


class Recommender:
    """
    OOP implementation of the recommendation logic.
    Required by tests/test_recommender.py
    """
    def __init__(
        self,
        songs: List[Song],
        weights: Optional[Dict[str, float]] = None,
        diversity: float = 0.0,
    ):
        self.songs = songs
        self.weights = weights
        self.diversity = diversity

    def recommend(self, user: UserProfile, k: int = 5) -> List[Song]:
        by_id = {song.id: song for song in self.songs}
        results = recommend_songs(
            _profile_to_prefs(user),
            [asdict(song) for song in self.songs],
            k=k,
            weights=self.weights,
            diversity=self.diversity,
        )
        return [by_id[song["id"]] for song, _, _ in results]

    def explain_recommendation(self, user: UserProfile, song: Song) -> str:
        prefs = _profile_to_prefs(user)
        score, reasons = score_song(prefs, asdict(song), self.weights)
        best = max_score(prefs, self.weights)
        detail = "; ".join(reasons) or "no strong match, closest available"
        return (
            f"{song.title} scored {score:.2f} of {best:.2f} "
            f"({confidence_label(score, best)} confidence): {detail}"
        )
