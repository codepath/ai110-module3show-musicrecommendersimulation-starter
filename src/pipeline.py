"""
The end-to-end pipeline shared by the CLI and the Streamlit app:

    request -> parse -> guardrails -> score and rank -> diversity -> explain -> log
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union

from src.guardrails import catalog_values, validate_k, validate_prefs
from src.parser import parse_request
from src.recommender import (
    Breakdown,
    confidence_label,
    max_score,
    recommend_songs,
    score_breakdown,
)
from src.run_log import log_run


@dataclass
class Recommendation:
    song: Dict
    score: float
    best_possible: float
    confidence: str
    explanation: str
    breakdown: Breakdown


@dataclass
class RunResult:
    request: Optional[str]
    prefs: Dict
    source: str  # "claude", "keywords" or "manual"
    warnings: List[str] = field(default_factory=list)
    recommendations: List[Recommendation] = field(default_factory=list)


def run(
    request: Union[str, Dict],
    songs: List[Dict],
    k: int = 5,
    weights: Optional[Dict[str, float]] = None,
    diversity: float = 0.0,
    use_llm: bool = True,
    log: bool = True,
) -> RunResult:
    """Runs the full pipeline for a free-text request or a ready-made preference dict."""
    if isinstance(request, str):
        parsed = parse_request(
            request,
            catalog_values(songs, "genre"),
            catalog_values(songs, "mood"),
            use_llm=use_llm,
        )
        raw_prefs, source, warnings, text = parsed.prefs, parsed.source, list(parsed.notes), request
    else:
        raw_prefs, source, warnings, text = request, "manual", [], None

    prefs, pref_warnings = validate_prefs(raw_prefs, songs)
    k, k_warnings = validate_k(k, len(songs))
    warnings += pref_warnings + k_warnings

    best = max_score(prefs, weights)
    recommendations = [
        Recommendation(
            song=song,
            score=score,
            best_possible=best,
            confidence=confidence_label(score, best),
            explanation=explanation,
            breakdown=score_breakdown(prefs, song, weights),
        )
        for song, score, explanation in recommend_songs(prefs, songs, k, weights, diversity)
    ]
    result = RunResult(text, prefs, source, warnings, recommendations)

    if log:
        log_run({
            "request": text,
            "source": source,
            "prefs": prefs,
            "warnings": warnings,
            "k": k,
            "diversity": diversity,
            "results": [
                {"id": r.song["id"], "title": r.song["title"], "score": round(r.score, 3),
                 "confidence": r.confidence}
                for r in recommendations
            ],
        })
    return result
