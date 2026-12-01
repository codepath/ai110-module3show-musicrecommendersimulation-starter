# 🎧 VibeFinder: Music Recommender Simulation

## Project Summary

VibeFinder takes a plain-language request such as *"chill lofi beats to study"*, turns it into a structured taste profile, and ranks a 30-song catalog against that profile. Every recommendation comes with a score breakdown and a confidence label, so you can see why each song was picked.

It extends the original scoring mini-project into an end-to-end system with five parts:

- **Language understanding.** Claude reads the request and returns a structured profile. If Claude is unavailable, a keyword parser takes over.
- **Guardrails.** Every profile is validated before it is scored, whether it came from Claude, the keyword parser, or a form.
- **Scoring and ranking.** A weighted, content-based score with an optional diversity re-rank.
- **Explanations.** Per-feature points, the best possible score, and a High / Medium / Low confidence label.
- **Evaluation.** A repeatable experiment script covering personas, an ablation, parser accuracy, and adversarial inputs.

---

## How The System Works

```mermaid
flowchart LR
    A[Request text] --> B{Claude available?}
    B -- yes --> C[Claude: structured profile]
    B -- no --> D[Keyword parser]
    C --> E[Guardrails]
    D --> E
    F[Manual profile] --> E
    E --> G[Score every song]
    G --> H[Rank + diversity re-rank]
    H --> I[Explanations + confidence]
    I --> J[CLI / Streamlit app]
    I --> K[Run log]
```

| Module | Responsibility |
|---|---|
| `src/parser.py` | Request text to raw preferences (Claude, with a keyword fallback) |
| `src/guardrails.py` | Validates and repairs preferences, and reports what it changed |
| `src/recommender.py` | Loads songs, scores, ranks, re-ranks for diversity, explains |
| `src/pipeline.py` | Connects the stages; shared by the CLI and the app |
| `src/run_log.py` | Appends each run to `logs/recommendations.jsonl` |
| `src/evaluate.py` | The experiments reported below |
| `app.py` | Streamlit interface |

### Song features and the taste profile

Each `Song` has a genre, mood, energy, tempo, valence, danceability and acousticness. A taste profile has four optional preferences: `genre`, `mood`, `energy` (0 to 1) and `likes_acoustic`.

### Scoring

| Feature | Max points | Rule |
|---|---|---|
| Genre | 2.0 | Full points for an exact match, half for a related genre ("indie pop" for "pop") |
| Mood | 1.5 | Full points for an exact match |
| Energy | 2.0 | `2.0 × (1 − |song energy − target|)` |
| Acoustic | 1.0 | Scaled by acousticness (or its inverse if the user dislikes acoustic music) |

A preference the user did not state is skipped and is left out of the maximum, so confidence is always the score divided by the best score that profile could reach: **High** at 75% or more, **Medium** at 50% or more, otherwise **Low**.

Songs are sorted by score. With `diversity > 0`, a greedy re-rank subtracts a penalty each time a candidate repeats an artist (full penalty) or genre (half penalty) that is already in the list.

### Guardrails

- Energy outside 0 to 1 is clamped; text, `NaN` and other non-numbers are dropped.
- Genres are lower-cased, aliased (`hip-hop` to `hip hop`) and spell-corrected (`synthwav` to `synthwave`).
- A genre the catalog does not carry is flagged: *"No 'punk' songs in the catalog, so results rely on your other preferences."*
- `k` is kept between 1 and 20. Results never contain duplicates.
- Claude's output is constrained to a JSON schema and then passes through the same checks as any other input. The request is passed to Claude as data, and nothing Claude returns can do more than fill those four fields.

---

## Getting Started

### Setup

1. Create a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Optional: let Claude read the requests. Without a key the keyword parser is used.

   Create a file named `.env` in the project folder (it is gitignored):

   ```
   ANTHROPIC_API_KEY=your-key
   ```

### Run it

```bash
python -m src.main                                   # two demo profiles
python -m src.main "upbeat pop for a party"          # describe what you want
python -m src.main "chill study music" --k 3 --diversity 0.5
python -m src.main "sad folk" --no-llm               # keyword parser only

streamlit run app.py                                 # web interface
python -m src.evaluate                               # experiments
```

### Running Tests

```bash
pytest
```

The 31 tests cover scoring, ranking, diversity, guardrails, the keyword parser, the Claude path (mocked) and the full pipeline.

---

## Sample Recommendation Output

```
$ python -m src.main "chill lofi beats to study" --k 3 --no-llm
Loaded songs: 30

Request : "chill lofi beats to study"
Profile : genre=lofi · mood=chill · energy=0.30 · acoustic=any  (from keywords)

 1. Library Rain by Paper Lanterns  [lofi · chill]
    ████████████████████  5.40/5.50  High confidence
    Because: genre match (lofi) (+2.00); mood match (chill) (+1.50); energy 0.35 vs target 0.30 (+1.90)

 2. Midnight Coding by LoRoom  [lofi · chill]
    ███████████████████░  5.26/5.50  High confidence
    Because: genre match (lofi) (+2.00); mood match (chill) (+1.50); energy 0.42 vs target 0.30 (+1.76)

 3. Deep Work by LoRoom  [lofi · focused]
    ██████████████░░░░░░  3.84/5.50  Medium confidence
    Because: genre match (lofi) (+2.00); energy 0.38 vs target 0.30 (+1.84)
```

A request the catalog cannot fully satisfy:

```
$ python -m src.main "sad acoustic punk songs, not too slow" --k 2 --no-llm
Profile : genre=punk · mood=sad · energy=any · acoustic=yes  (from keywords)
  ! No 'punk' songs in the catalog, so results rely on your other preferences.
```

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or demo video link here -->

---

## Experiments You Tried

All numbers come from `python -m src.evaluate`, which is deterministic.

### Ten personas, top 5 each

| Metric | Result |
|---|---|
| Top pick has the requested genre (8 personas whose genre is in the catalog) | 8 of 8 |
| Mean energy error in the top 5 | 0.086 |
| Mean distinct artists in the top 5 | 3.8 |
| Catalog coverage (songs that appear for at least one persona) | 90% |

Two personas were designed to be hard:

- **Sad but high energy** (`mood=sad, energy=0.95`): the top pick was *Second Chances* (energy 0.36). The mood match outweighs the energy gap, and the mean energy error rises to 0.264, three times the average. The catalog has no sad, high-energy song.
- **Punk** (not in the catalog): the system warns the user and falls back to mood and energy; all five results are intense.

### Diversity re-ranking

| Diversity | Genre top-1 accuracy | Mean energy error | Distinct artists in top 5 | Coverage |
|---|---|---|---|---|
| 0.0 | 1.00 | 0.086 | 3.8 | 0.90 |
| 0.5 | 1.00 | 0.090 | 4.3 | 0.87 |
| 1.0 | 1.00 | 0.090 | 4.3 | 0.90 |

A setting of 0.5 adds half an artist per list for almost no loss in fit. Raising it to 1.0 gives nothing more.

### Ablation: remove one weight at a time

| Weight set to 0 | Mean top-5 overlap with baseline | Personas whose #1 changed |
|---|---|---|
| Genre | 0.86 | 4 of 10 |
| Mood | 0.72 | 2 of 10 |
| Energy | 0.82 | 1 of 10 |
| Acoustic | 1.00 | 1 of 10 |

Genre decides the top pick most often. Mood reshapes the rest of the list the most. The acoustic weight never changes which five songs appear.

### Keyword parser and guardrails

- **Keyword parser:** 10 of 12 labelled requests parsed correctly. The two failures are *"nothing too sleepy, I need to wake up"* and *"songs that sound like a rainy afternoon"*, which need real language understanding. These are the cases Claude is there for.
- **Guardrails:** 12 of 12 adversarial inputs handled without a crash and with a warning shown (out-of-range energy, `NaN`, wrong types, unknown and misspelled genres, an empty profile, a non-dict input, and bad values of `k`).

The Claude path is covered by mocked tests only. It has not yet been run against the live API from this repository.

---

## Limitations and Risks

- **Tiny catalog.** 30 fictional songs; four genres have a single song, so a "metal" fan gets one true match and then near misses.
- **Exact-match labels.** "chill" and "relaxed" are treated as unrelated moods, and genres are only related if they share a word.
- **Genre can dominate.** A genre match is worth as much as perfect energy, so same-genre songs with the wrong mood can outrank a better overall fit.
- **Unused features.** Tempo, valence and danceability are loaded but not scored.
- **Keyword parser.** It skips negated words but cannot invert them, and it misses implied meaning.
- **No learning.** Nothing is learned from listening history, skips or feedback.

More detail is in the [**Model Card**](model_card.md).

---

## Reflection

Read and complete `model_card.md`:

[**Model Card**](model_card.md)

Before this project I thought of a recommender as something that somehow "knows" what I like. Building one showed me it's really just a way of turning preferences into numbers and adding them up. Every song gets points for matching my genre, my mood, how close its energy is to what I asked for, and whether it's as acoustic as I want. The highest total wins. What looks like a prediction is a set of choices I made about what matters and how much. That became obvious when I ran the ablation test: setting the genre weight to zero changed the top pick for 4 of my 10 test personas, while removing the acoustic weight didn't change which five songs showed up at all. Two numbers I picked almost casually ended up with very different amounts of influence, and I only found that out by measuring it.

The bias part surprised me more. I never wrote anything unfair on purpose, but the catalog did it for me. Lofi has four songs and reggae has one, so a lofi fan gets a full list of real matches and a reggae fan gets one song and then whatever is closest. Happy and intense songs outnumber sad and romantic ones three to one. And when I asked for something sad but high energy, the system gave me a slow sad song, because one matching label was worth more than a big miss on energy. None of that shows up unless you go looking for it, which is why I'm glad the system shows its score breakdown and warns people when the catalog can't give them what they asked for. I'd rather it admit a weak match than sound confident about it.
