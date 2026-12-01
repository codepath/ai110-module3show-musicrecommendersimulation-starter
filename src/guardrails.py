"""
Input guardrails: turn whatever came in (typed by a user, or produced by the
language model) into a safe, well-formed taste profile, and say what was changed.
"""

import difflib
import math
from typing import Any, Dict, List, Optional, Tuple

GENRE_ALIASES = {
    "hip-hop": "hip hop",
    "hiphop": "hip hop",
    "rap": "hip hop",
    "rnb": "r&b",
    "r and b": "r&b",
    "lo-fi": "lofi",
    "lo fi": "lofi",
    "edm": "electronic",
    "techno": "electronic",
    "orchestral": "classical",
}

MAX_K = 20


def catalog_values(songs: List[Dict], field: str) -> List[str]:
    """Sorted unique values of a text field (genre, mood) across the catalog."""
    return sorted({song[field] for song in songs})


def _clean_text(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    return text if text and text not in ("unspecified", "none", "any") else None


def _check_label(value: Any, known: List[str], label: str, warnings: List[str]) -> Optional[str]:
    text = _clean_text(value)
    if text is None:
        return None
    if label == "genre":
        text = GENRE_ALIASES.get(text, text)
    if text in known:
        return text

    close = difflib.get_close_matches(text, known, n=1, cutoff=0.8)
    if close:
        warnings.append(f"Read {label} '{text}' as '{close[0]}'.")
        return close[0]

    warnings.append(
        f"No '{text}' songs in the catalog, so results rely on your other preferences."
    )
    return text


def _check_energy(value: Any, warnings: List[str]) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        warnings.append("Ignored energy: expected a number between 0 and 1.")
        return None
    try:
        energy = float(value)
    except (TypeError, ValueError):
        warnings.append(f"Ignored energy '{value}': expected a number between 0 and 1.")
        return None
    if math.isnan(energy) or math.isinf(energy):
        warnings.append("Ignored energy: expected a number between 0 and 1.")
        return None
    if not 0.0 <= energy <= 1.0:
        clamped = min(1.0, max(0.0, energy))
        warnings.append(f"Energy {energy:g} is outside 0 to 1, using {clamped:g}.")
        return clamped
    return energy


def _check_acoustic(value: Any, warnings: List[str]) -> Optional[bool]:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "yes"):
            return True
        if text in ("false", "no"):
            return False
        if text in ("", "unspecified", "none", "any"):
            return None
    warnings.append(f"Ignored acoustic preference '{value}': expected true or false.")
    return None


def validate_prefs(raw: Any, songs: List[Dict]) -> Tuple[Dict, List[str]]:
    """
    Returns (clean_prefs, warnings). clean_prefs always has exactly the keys
    genre, mood, energy and likes_acoustic; None means "not specified".
    """
    warnings: List[str] = []
    if not isinstance(raw, dict):
        raw = {}
        warnings.append("Could not read the preferences, starting from an empty profile.")

    prefs = {
        "genre": _check_label(raw.get("genre"), catalog_values(songs, "genre"), "genre", warnings),
        "mood": _check_label(raw.get("mood"), catalog_values(songs, "mood"), "mood", warnings),
        "energy": _check_energy(raw.get("energy"), warnings),
        "likes_acoustic": _check_acoustic(raw.get("likes_acoustic"), warnings),
    }

    if all(value is None for value in prefs.values()):
        warnings.append(
            "No preferences detected. Try naming a genre, a mood, or an activity."
        )
    return prefs, warnings


def validate_k(k: Any, catalog_size: int) -> Tuple[int, List[str]]:
    """Keeps the number of recommendations between 1 and the catalog size (max 20)."""
    warnings: List[str] = []
    upper = max(1, min(MAX_K, catalog_size))
    try:
        requested = int(k)
    except (TypeError, ValueError):
        return min(5, upper), [f"Ignored k '{k}', showing {min(5, upper)} songs."]
    clamped = min(upper, max(1, requested))
    if clamped != requested:
        warnings.append(f"Asked for {requested} songs, showing {clamped}.")
    return clamped, warnings
