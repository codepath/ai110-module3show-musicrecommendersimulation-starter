"""
Streamlit front end for the music recommender.

    streamlit run app.py
"""

import pandas as pd
import streamlit as st

from src import evaluate
from src.guardrails import catalog_values
from src.pipeline import RunResult, run
from src.recommender import DEFAULT_WEIGHTS, load_songs

EXAMPLES = [
    "upbeat pop for a party",
    "chill lofi beats to study",
    "intense metal for the gym",
    "sad acoustic folk songs",
    "moody synthwave for a night drive",
]
CONFIDENCE_COLORS = {"High": "green", "Medium": "orange", "Low": "red"}
SOURCE_LABELS = {
    "claude": "Understood by Claude",
    "keywords": "Understood by the keyword parser",
    "manual": "Set manually",
}

st.set_page_config(page_title="VibeFinder", page_icon="🎧", layout="wide")


@st.cache_data
def get_songs() -> list:
    return load_songs("data/songs.csv")


def sidebar_settings() -> dict:
    with st.sidebar:
        st.header("Settings")
        k = st.slider("Number of songs", 1, 10, 5)
        diversity = st.slider(
            "Diversity", 0.0, 2.0, 0.0, 0.25,
            help="Penalty for repeating an artist or genre in the results.",
        )
        use_llm = st.toggle(
            "Use Claude to read requests", value=True,
            help="Falls back to the keyword parser if Claude is unavailable.",
        )
        st.subheader("Scoring weights")
        weights = {
            feature: st.slider(feature.capitalize(), 0.0, 4.0, default, 0.25)
            for feature, default in DEFAULT_WEIGHTS.items()
        }
    return {"k": k, "diversity": diversity, "use_llm": use_llm, "weights": weights}


def manual_profile(songs: list) -> dict:
    any_option = "Any"
    genre_col, mood_col, energy_col, acoustic_col = st.columns(4)
    genre = genre_col.selectbox("Genre", [any_option] + catalog_values(songs, "genre"))
    mood = mood_col.selectbox("Mood", [any_option] + catalog_values(songs, "mood"))
    energy = energy_col.slider("Energy", 0.0, 1.0, 0.5, 0.05)
    acoustic = acoustic_col.selectbox("Acoustic", [any_option, "Yes", "No"])
    return {
        "genre": None if genre == any_option else genre,
        "mood": None if mood == any_option else mood,
        "energy": energy,
        "likes_acoustic": {any_option: None, "Yes": True, "No": False}[acoustic],
    }


def show_profile(result: RunResult) -> None:
    prefs = result.prefs
    st.caption(SOURCE_LABELS[result.source])
    genre_col, mood_col, energy_col, acoustic_col = st.columns(4)
    genre_col.metric("Genre", prefs["genre"] or "any")
    mood_col.metric("Mood", prefs["mood"] or "any")
    energy_col.metric("Energy", "any" if prefs["energy"] is None else f"{prefs['energy']:.2f}")
    acoustic_col.metric("Acoustic", {True: "yes", False: "no", None: "any"}[prefs["likes_acoustic"]])
    for warning in result.warnings:
        st.warning(warning, icon="⚠️")


def show_recommendations(result: RunResult) -> None:
    for rank, rec in enumerate(result.recommendations, start=1):
        song = rec.song
        with st.container(border=True):
            info_col, score_col = st.columns([3, 2])
            info_col.markdown(f"**{rank}. {song['title']}**  \n{song['artist']}")
            info_col.caption(f"{song['genre']} · {song['mood']} · {song['tempo_bpm']:.0f} bpm")
            ratio = rec.score / rec.best_possible if rec.best_possible else 0.0
            score_col.progress(ratio, text=f"{rec.score:.2f} of {rec.best_possible:.2f} points")
            score_col.markdown(
                f":{CONFIDENCE_COLORS[rec.confidence]}[{rec.confidence} confidence]"
            )
            with st.expander("Why this song?"):
                breakdown = pd.DataFrame(rec.breakdown, columns=["Feature", "Points", "Reason"])
                st.dataframe(
                    breakdown, hide_index=True, width="stretch",
                    column_config={"Points": st.column_config.NumberColumn(format="%.2f")},
                )


def show_catalog_chart(result: RunResult, songs: list) -> None:
    picked = {rec.song["id"] for rec in result.recommendations}
    chart = pd.DataFrame(songs)
    chart["Shown"] = chart["id"].map(lambda i: "Recommended" if i in picked else "Rest of catalog")
    st.caption("Where the picks sit in the catalog: energy against acousticness.")
    st.scatter_chart(chart, x="energy", y="acousticness", color="Shown", height=320)


def recommend_tab(songs: list, settings: dict) -> None:
    mode = st.radio("How do you want to ask?", ["Describe it", "Set it manually"],
                    horizontal=True, label_visibility="collapsed")

    if mode == "Describe it":
        example = st.pills("Try one", EXAMPLES, label_visibility="collapsed")
        text = st.text_input("What do you want to hear?", value=example or "",
                             placeholder="e.g. calm jazz for a rainy evening")
        request = text.strip()[:300]
        if not request:
            st.info("Describe a mood, a genre, or what you're doing.")
            return
    else:
        request = manual_profile(songs)

    result = run(request, songs, **settings)
    show_profile(result)

    results_col, chart_col = st.columns([3, 2])
    with results_col:
        show_recommendations(result)
    with chart_col:
        show_catalog_chart(result, songs)


def evaluation_tab(songs: list) -> None:
    st.caption("Repeatable experiments. They use the default weights and the keyword parser.")

    summary = evaluate.summarize(evaluate.evaluate_personas(songs), len(songs))
    for column, (label, value) in zip(st.columns(len(summary)), summary.items()):
        column.metric(label.capitalize(), value)

    st.subheader("Personas")
    personas = pd.DataFrame(evaluate.evaluate_personas(songs)).drop(columns="ids")
    st.dataframe(personas.astype(str), hide_index=True, width="stretch")

    st.subheader("Ablation: remove one weight at a time")
    st.dataframe(pd.DataFrame(evaluate.ablation(songs)), hide_index=True, width="stretch")

    parser_col, guard_col = st.columns(2)
    parser_col.subheader("Keyword parser")
    parser_col.dataframe(pd.DataFrame(evaluate.evaluate_parser(songs)), hide_index=True,
                         width="stretch")
    guard_col.subheader("Guardrails")
    guard_col.dataframe(pd.DataFrame(evaluate.evaluate_guardrails(songs)), hide_index=True,
                        width="stretch")


def main() -> None:
    songs = get_songs()
    settings = sidebar_settings()

    st.title("🎧 VibeFinder")
    st.caption(f"Tell it what you want to hear. It ranks {len(songs)} songs and shows its reasoning.")

    recommend, catalog, evaluation = st.tabs(["Recommend", "Catalog", "Evaluation"])
    with recommend:
        recommend_tab(songs, settings)
    with catalog:
        st.dataframe(pd.DataFrame(songs), hide_index=True, width="stretch")
    with evaluation:
        evaluation_tab(songs)


main()
