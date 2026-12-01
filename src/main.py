"""
Command line runner for the Music Recommender Simulation.

    python -m src.main                                  # demo profiles
    python -m src.main "upbeat pop for a party"         # describe what you want
    python -m src.main "chill study music" --k 3 --diversity 0.5
"""

import argparse

from src.pipeline import RunResult, run
from src.recommender import load_songs

DEMO_PROFILES = [
    {"genre": "pop", "mood": "happy", "energy": 0.8},
    {"genre": "lofi", "mood": "focused", "energy": 0.35, "likes_acoustic": True},
]

BAR_WIDTH = 20


def _format_prefs(prefs: dict) -> str:
    acoustic = {True: "yes", False: "no", None: "any"}[prefs["likes_acoustic"]]
    energy = "any" if prefs["energy"] is None else f"{prefs['energy']:.2f}"
    return (
        f"genre={prefs['genre'] or 'any'} · mood={prefs['mood'] or 'any'} · "
        f"energy={energy} · acoustic={acoustic}"
    )


def print_result(result: RunResult) -> None:
    print()
    if result.request:
        print(f'Request : "{result.request}"')
    print(f"Profile : {_format_prefs(result.prefs)}  (from {result.source})")
    for warning in result.warnings:
        print(f"  ! {warning}")
    print()

    for rank, rec in enumerate(result.recommendations, start=1):
        song = rec.song
        filled = round(BAR_WIDTH * rec.score / rec.best_possible) if rec.best_possible else 0
        bar = "█" * filled + "░" * (BAR_WIDTH - filled)
        print(f"{rank:>2}. {song['title']} by {song['artist']}  [{song['genre']} · {song['mood']}]")
        print(f"    {bar}  {rec.score:.2f}/{rec.best_possible:.2f}  {rec.confidence} confidence")
        print(f"    Because: {rec.explanation}")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Recommend songs from a small catalog.")
    parser.add_argument("request", nargs="?", help='what you want to hear, e.g. "chill lofi to study"')
    parser.add_argument("--k", type=int, default=5, help="number of songs (default 5)")
    parser.add_argument("--diversity", type=float, default=0.0,
                        help="penalty for repeating an artist or genre (default 0)")
    parser.add_argument("--no-llm", action="store_true", help="use the keyword parser only")
    parser.add_argument("--songs", default="data/songs.csv", help="path to the catalog CSV")
    args = parser.parse_args()

    songs = load_songs(args.songs)
    print(f"Loaded songs: {len(songs)}")

    requests = [args.request] if args.request else DEMO_PROFILES
    for request in requests:
        print_result(run(request, songs, k=args.k, diversity=args.diversity,
                         use_llm=not args.no_llm))


if __name__ == "__main__":
    main()
