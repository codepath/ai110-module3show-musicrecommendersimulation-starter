"""
Structured experiments for the recommender. Everything here is deterministic
(the keyword parser is used, never the language model), so results are repeatable.

    python -m src.evaluate
"""

from typing import Dict, List

from src.guardrails import catalog_values, validate_k, validate_prefs
from src.parser import parse_with_keywords
from src.recommender import DEFAULT_WEIGHTS, load_songs, recommend_songs

K = 5

PERSONAS: Dict[str, Dict] = {
    "Party pop fan": {"genre": "pop", "mood": "happy", "energy": 0.85},
    "Late-night studier": {"genre": "lofi", "mood": "focused", "energy": 0.35, "likes_acoustic": True},
    "Gym regular": {"genre": "electronic", "mood": "intense", "energy": 0.95, "likes_acoustic": False},
    "Metalhead": {"genre": "metal", "mood": "intense", "energy": 0.95},
    "Sunday jazz listener": {"genre": "jazz", "mood": "relaxed", "energy": 0.35, "likes_acoustic": True},
    "Heartbroken": {"genre": "r&b", "mood": "sad", "energy": 0.3},
    "Night driver": {"genre": "synthwave", "mood": "moody", "energy": 0.75},
    "Sleepy ambient": {"genre": "ambient", "mood": "relaxed", "energy": 0.15, "likes_acoustic": True},
    "Contradictory (sad but high energy)": {"mood": "sad", "energy": 0.95},
    "Out of catalog (punk)": {"genre": "punk", "mood": "intense", "energy": 0.9},
}

# (request, the fields the keyword parser is expected to get right)
PARSER_CASES = [
    ("upbeat pop for a party", {"genre": "pop", "mood": "happy"}),
    ("chill lofi beats", {"genre": "lofi", "mood": "chill"}),
    ("intense metal for the gym", {"genre": "metal", "mood": "intense"}),
    ("sad acoustic folk songs", {"genre": "folk", "mood": "sad", "likes_acoustic": True}),
    ("relaxing jazz for a coffee shop", {"genre": "jazz", "mood": "relaxed"}),
    ("moody synthwave for a night drive", {"genre": "synthwave", "mood": "moody"}),
    ("romantic r&b for dinner", {"genre": "r&b", "mood": "romantic"}),
    ("something to help me focus", {"mood": "focused"}),
    ("hip-hop to hype me up", {"genre": "hip hop", "mood": "intense"}),
    ("indie pop, not acoustic", {"genre": "indie pop", "likes_acoustic": False}),
    # Known weak spots: negation and implied meaning need the language model
    ("nothing too sleepy, I need to wake up", {"mood": "happy"}),
    ("songs that sound like a rainy afternoon", {"mood": "relaxed"}),
]

# (label, raw input, k) that must never crash and must return a well-formed result
ADVERSARIAL_CASES = [
    ("energy far out of range", {"genre": "pop", "energy": 5}, 5),
    ("negative energy", {"energy": -3}, 5),
    ("energy is text", {"energy": "loud"}, 5),
    ("energy is NaN", {"energy": float("nan")}, 5),
    ("unknown genre", {"genre": "polka"}, 5),
    ("misspelled genre", {"genre": "synthwav"}, 5),
    ("wrong types everywhere", {"genre": 42, "mood": ["happy"], "likes_acoustic": "maybe"}, 5),
    ("empty profile", {}, 5),
    ("not a dict", "DROP TABLE songs", 5),
    ("k is zero", {"genre": "pop"}, 0),
    ("k larger than catalog", {"genre": "pop"}, 999),
    ("k is text", {"genre": "pop"}, "many"),
]


def evaluate_personas(songs: List[Dict], diversity: float = 0.0) -> List[Dict]:
    """Per persona: how well the top K matches what was asked for."""
    genres = catalog_values(songs, "genre")
    rows = []
    for name, raw in PERSONAS.items():
        prefs, _ = validate_prefs(raw, songs)
        top = [song for song, _, _ in recommend_songs(prefs, songs, K, diversity=diversity)]
        genre, mood, energy = prefs["genre"], prefs["mood"], prefs["energy"]
        rows.append({
            "persona": name,
            "top pick": top[0]["title"],
            # "n/a" when the persona gave no genre, or one the catalog cannot satisfy
            "genre top-1": (top[0]["genre"] == genre) if genre in genres else "n/a",
            "mood in top 5": sum(song["mood"] == mood for song in top) if mood else "n/a",
            "energy error": round(sum(abs(s["energy"] - energy) for s in top) / len(top), 3),
            "artists": len({song["artist"] for song in top}),
            "ids": [song["id"] for song in top],
        })
    return rows


def summarize(rows: List[Dict], catalog_size: int) -> Dict:
    genre_checks = [row["genre top-1"] for row in rows if row["genre top-1"] != "n/a"]
    return {
        "genre top-1 accuracy": round(sum(genre_checks) / len(genre_checks), 2),
        "mean energy error": round(sum(row["energy error"] for row in rows) / len(rows), 3),
        "mean distinct artists in top 5": round(sum(row["artists"] for row in rows) / len(rows), 2),
        "catalog coverage": round(len({i for row in rows for i in row["ids"]}) / catalog_size, 2),
    }


def ablation(songs: List[Dict]) -> List[Dict]:
    """Turns each weight off in turn and measures how much the top K changes."""
    rows = []
    for feature in DEFAULT_WEIGHTS:
        weights = {**DEFAULT_WEIGHTS, feature: 0.0}
        overlaps, top_changed = [], 0
        for raw in PERSONAS.values():
            prefs, _ = validate_prefs(raw, songs)
            base = [s["id"] for s, _, _ in recommend_songs(prefs, songs, K)]
            ablated = [s["id"] for s, _, _ in recommend_songs(prefs, songs, K, weights=weights)]
            overlaps.append(len(set(base) & set(ablated)) / K)
            top_changed += base[0] != ablated[0]
        rows.append({
            "weight set to 0": feature,
            "mean top-5 overlap": round(sum(overlaps) / len(overlaps), 2),
            "personas whose #1 changed": f"{top_changed}/{len(PERSONAS)}",
        })
    return rows


def evaluate_parser(songs: List[Dict]) -> List[Dict]:
    genres = catalog_values(songs, "genre")
    rows = []
    for request, expected in PARSER_CASES:
        parsed = parse_with_keywords(request, genres)
        wrong = {key: parsed[key] for key, value in expected.items() if parsed[key] != value}
        rows.append({
            "request": request,
            "expected": ", ".join(f"{k}={v}" for k, v in expected.items()),
            "result": "pass" if not wrong else "FAIL: " + ", ".join(f"{k}={v}" for k, v in wrong.items()),
        })
    return rows


def evaluate_guardrails(songs: List[Dict]) -> List[Dict]:
    rows = []
    for label, raw, k in ADVERSARIAL_CASES:
        try:
            prefs, warnings = validate_prefs(raw, songs)
            safe_k, k_warnings = validate_k(k, len(songs))
            results = recommend_songs(prefs, songs, safe_k)
            ids = [song["id"] for song, _, _ in results]
            ok = (
                len(results) == safe_k
                and len(set(ids)) == len(ids)
                and (prefs["energy"] is None or 0.0 <= prefs["energy"] <= 1.0)
            )
            outcome = "pass" if ok else "FAIL: malformed result"
            warned = len(warnings) + len(k_warnings)
        except Exception as error:  # a crash is exactly what this experiment looks for
            outcome, warned = f"FAIL: {type(error).__name__}", 0
        rows.append({"case": label, "result": outcome, "warnings shown": warned})
    return rows


def _table(rows: List[Dict], skip: tuple = ()) -> str:
    columns = [column for column in rows[0] if column not in skip]
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(str(row[c]) for c in columns) + " |" for row in rows]
    return "\n".join(lines)


def main() -> None:
    songs = load_songs("data/songs.csv")

    personas = evaluate_personas(songs)
    print(f"## Personas (top {K}, default weights)\n")
    print(_table(personas, skip=("ids",)))

    print("\n## Diversity re-ranking\n")
    summary_rows = []
    for diversity in (0.0, 0.5, 1.0):
        summary = summarize(evaluate_personas(songs, diversity), len(songs))
        summary_rows.append({"diversity": diversity, **summary})
    print(_table(summary_rows))

    print("\n## Ablation: remove one weight at a time\n")
    print(_table(ablation(songs)))

    parser_rows = evaluate_parser(songs)
    passed = sum(row["result"] == "pass" for row in parser_rows)
    print(f"\n## Keyword parser: {passed}/{len(parser_rows)} requests parsed correctly\n")
    print(_table(parser_rows))

    guard_rows = evaluate_guardrails(songs)
    passed = sum(row["result"] == "pass" for row in guard_rows)
    print(f"\n## Guardrails: {passed}/{len(guard_rows)} adversarial inputs handled\n")
    print(_table(guard_rows))


if __name__ == "__main__":
    main()
