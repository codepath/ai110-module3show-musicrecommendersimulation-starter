# AI Interactions Log

> **Stretch features only.** Only fill in the sections that apply to stretch features you attempted. If you did not attempt a stretch feature, leave its section blank or delete it. This file is not required for the core project.

---

## Agentic Workflow (SF8)

> Document your experience using an AI agent (e.g., Cursor Agent, Claude, Copilot) to make multi-step changes autonomously.

**What task did you give the agent?**

Using Claude Code, I asked for features that would extend the starter recommender to meet the final project requirements, then asked it to plan and implement them.

**Prompts used:**

1. "what features can i add based on this that can make this project better based on the requirements" (with the project learning goals pasted in)
2. "implement this in clean, appealing way"
3. "plan the feature first" (I stopped the implementation and reviewed a written plan before approving it)

**What did the agent generate or change?**

- `src/recommender.py`: implemented loading, scoring, ranking, diversity re-ranking and explanations
- New modules: `src/guardrails.py`, `src/parser.py`, `src/pipeline.py`, `src/run_log.py`, `src/evaluate.py`
- `src/main.py`: rewritten as a CLI that accepts a free-text request
- `app.py`: Streamlit interface
- `data/songs.csv`: 20 fictional songs added (10 to 30)
- `tests/`: 29 new tests (31 in total)
- `README.md` and `model_card.md`: documentation and evaluation results
- Commands run: `pytest`, `python -m src.main`, `python -m src.evaluate`, and a headless Streamlit smoke test

**What did you verify or fix manually?**

<!-- Describe anything the agent got wrong or that required human review -->

---

## Design Pattern (SF10)

> Document how AI helped you choose or implement a design pattern.

**Which design pattern did you use?**

<!-- e.g., Strategy, Factory, Observer, etc. -->

**How did AI help you brainstorm or implement it?**

<!-- Describe the conversation or suggestions that led to your decision -->

**How does the pattern appear in your final code?**

<!-- Point to the relevant class or method -->
