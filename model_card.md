# 🎧 Model Card: Music Recommender Simulation

## 1. Model Name

**VibeFinder**

---

## 2. Intended Use

VibeFinder suggests songs from a small catalog based on a short description of what someone wants to hear, such as *"upbeat pop for a party"*, or on a profile set by hand.

- It assumes the listener can describe their taste with a genre, a mood, an energy level and whether they like acoustic music.
- It is a classroom project for exploring how recommenders work. It is not meant for real listeners or real catalogs.
- It should not be used to draw conclusions about a person from the music they ask for.

---

## 3. How the Model Works

Think of it as a judge with a scorecard. For each song, the judge asks up to four questions:

1. Is it the genre you asked for? (2 points, or 1 point for a close relative such as indie pop when you asked for pop)
2. Is it the mood you asked for? (1.5 points)
3. How close is its energy to what you wanted? (up to 2 points, fewer the further away it is)
4. Is it as acoustic, or as non-acoustic, as you like? (up to 1 point)

Questions you gave no opinion on are skipped. The points are added up, the songs are sorted, and the top few are returned. Each one comes with its scorecard and a confidence label that says how close it came to a perfect score.

Before the judge starts, the request is turned into a profile. Claude, a language model, reads the sentence and fills in the four answers. If Claude cannot be reached, a simpler keyword matcher does the job. Either way the profile is checked first: impossible values are fixed, typos in genre names are corrected, and the user is told when the catalog has nothing in the genre they asked for.

An optional diversity setting stops the list from filling up with one artist or one genre.

Changes from the starter: the scoring, ranking and explanation logic were all unimplemented. Everything above was added, along with the language parsing, the guardrails, the diversity re-rank, the evaluation script and the web interface.

---

## 4. Data

- **30 songs**, all fictional. The starter had 10; 20 were added to cover more genres and moods.
- **16 genres:** lofi (4 songs); pop, indie pop, rock, ambient, jazz, synthwave, folk, hip hop, r&b, classical and electronic (2 each); metal, country, latin and reggae (1 each).
- **8 moods:** happy (6), intense (6), chill (4), moody (4), relaxed (3), focused (3), sad (2), romantic (2).
- The feature values (energy, valence and so on) were written by hand, not measured from audio.
- Missing: lyrics, language, release year, popularity, and most of the world's genres. There is no listening history, so nothing is personalised beyond the stated profile.

---

## 5. Strengths

- **Clear, common requests work well.** For all 8 test personas whose genre is in the catalog, the top pick had the requested genre, and the average energy error in the top 5 was 0.086 on a 0 to 1 scale.
- **Every result is explainable.** The points for each feature are shown, so a surprising pick can be traced to its cause.
- **It is honest about weak matches.** A request for punk produces a warning and Low or Medium confidence labels, not a confident wrong answer.
- **It does not break on bad input.** All 12 adversarial inputs in the evaluation were handled with a warning.

---

## 6. Limitations and Bias

- **Catalog imbalance.** Lofi has four songs and metal, country, latin and reggae have one each. A lofi fan gets a full list of true matches; a reggae fan gets one and then songs from other genres. Happy and intense moods have three times as many songs as sad and romantic.
- **Whose taste is represented.** The genres are mostly Western and English-language categories. Listeners of anything else are told the catalog has nothing for them.
- **Genre can dominate.** A genre match is worth as much as a perfect energy match, so a same-genre song with the wrong mood can outrank a better overall fit. This also creates a filter bubble: without the diversity setting, the list stays inside one genre.
- **Labels are all-or-nothing.** "Chill" and "relaxed" score as completely different moods.
- **Contradictory requests.** For "sad but high energy", the mood match won and the top pick had an energy of 0.36 against a target of 0.95.
- **Unused information.** Tempo, valence and danceability are ignored.
- **The fallback parser is shallow.** It got 10 of 12 test requests right and failed on the two that needed interpretation.
- **Reliance on a language model.** Claude's reading of a request can differ between runs, and requests are sent to an external service. Its output is restricted to four fields and re-checked, but its interpretation is not independently verified.

---

## 7. Evaluation

`python -m src.evaluate` runs four repeatable experiments:

- **Ten personas**, including two built to be hard (a contradictory profile and a genre the catalog lacks). Measured: whether the top pick has the requested genre, how many of the top 5 have the requested mood, the energy error, and artist variety.
- **An ablation.** Each weight was set to zero in turn. Removing genre changed the top pick for 4 of 10 personas; removing mood changed the most songs in the top 5; the acoustic weight never changed which five songs appeared.
- **Diversity.** A setting of 0.5 raised distinct artists per list from 3.8 to 4.3 with almost no change in fit.
- **Parser and guardrail checks** on 12 labelled requests and 12 adversarial inputs.

31 automated tests cover the same behaviour. The Claude path was tested with a mock, not against the live service.

Full tables are in the [README](README.md#experiments-you-tried).

---

## 8. Future Work

- Score tempo, valence and danceability, and treat similar moods and genres as partial matches.
- Let users give feedback ("more like this", "too slow") and adjust the profile.
- Evaluate Claude's parsing against the labelled requests, including the two the keyword parser fails.
- Grow and rebalance the catalog, or use measured audio features.
- Build playlists with a shape, such as rising energy for a workout.

---

## 9. Personal Reflection

The biggest thing I learned is that a recommender is only as fair as its data and its weights, and both of those are decisions somebody made. In my case that somebody was me. I worked with an AI coding assistant to plan and build a lot of this, and reading through the scoring logic and the evaluation results is what made it click for me. It wasn't the code so much as seeing the numbers come out.

The result I didn't expect was the "sad but high energy" test. I assumed the system would find some kind of middle ground. It handed me a song with an energy of 0.36 when I'd asked for 0.95, because the mood label matched and that was enough to win. I also didn't expect the keyword parser to do as well as it did (10 out of 12) and then fail completely on a sentence like "nothing too sleepy, I need to wake up." That was a good reminder of why the language model is there.

I look at music apps differently now. When a playlist feels a bit off, I find myself wondering which feature got weighted too heavily, or whether the catalog just didn't have what I wanted and the app didn't tell me. I also notice that real apps almost never explain their picks. After building something that does, that feels like a choice they're making, not a limitation.
