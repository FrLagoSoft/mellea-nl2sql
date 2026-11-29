# mellea-nl2sql
FIU Student Mellea Project: Ask-Your-Database

Ask a real database questions in plain English and get real answers back — built with Mellea so the generated SQL is validated and automatically repaired if it's wrong.

## Setup
Python 3.11+
pip install mellea
A backend: Ollama running an IBM Granite model locally, or a hosted Granite endpoint
Pick a database

## How to contribute
Fork this repo, pick an open issue, and open a pull request. The interface (CLI, notebook, or web app) is your team's choice

## Group 3: Baseline (issue #15)

The "before Mellea" version: the model writes SQL once, with no checking and no retries.

| File | What it does |
|---|---|
| `baseline.py` | `generate_sql(question)` asks Granite for SQL once (`strategy=None`, so no validation). It reads the table definitions from `data/movielens.db`, the same way Group 4's Mellea version does, so both are told about the same tables. |
| `scripts/setup_db.py` | Downloads MovieLens "small" and builds `data/movielens.db` (same tables as Group 4's) |
| `run_baseline.py` | Runs every question in `tests/questions.json` and saves results to `results/baseline_sql.json` |
| `tests/questions.json` | Group 2's 32 questions, copied from their PR #18, with `gold_sql` + `expected_rows` filled in by `tests/gold_sql.py` |

### Run it

You need Python 3.11+ and [Ollama](https://ollama.com) running.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull granite4.1:3b

python scripts/setup_db.py   # once: builds data/movielens.db
python run_baseline.py       # about 2-3 minutes
```

### Latest result (Nov 28, 2026, granite4.1:3b)

- SQL produced for **32/32** questions
- **29** ran, **3** crashed (q023, q031, q032)
- "Ran" doesn't mean "correct." For example, q030 asks for a user's age (the database has no ages); the SQL ran but made up an answer. Accuracy is measured in #16.

## Group 3: Baseline score (issue #16)

Group 2's answer key (#10) and scorer (#11) aren't written yet, so we wrote our own to be able to grade.

| File | What it does |
|---|---|
| `tests/gold_sql.py` | The answer key: the correct SQL for each question. Run it to fill `gold_sql` and `expected_rows` in `tests/questions.json` |
| `scorer.py` | `score(generate_fn)` runs a generator on every question and grades it; `is_correct()` grades one answer |
| `score_baseline.py` | Grades the saved baseline SQL in `results/baseline_sql.json` (no model needed) and writes `results/baseline_score.json` |

```bash
python run_baseline.py     # needs Ollama
python score_baseline.py
```

**How answers are graded:** the model's result must contain the same rows as the answer key's (row order doesn't matter, extra columns are fine, numbers compared to 2 decimals). For ties (q017, q023) any of the tied answers counts. The 3 trick questions (q030-q032) only count as right if the model doesn't write a query, since the database can't answer them.

### Result (Nov 28, 2026, granite4.1:3b)

| Metric | Baseline |
|---|---|
| **Accuracy** | **23/32 (71.9%)** |
| **Failure rate** (query crashed) | **3/32 (9.4%)** |

- Wrong: q017, q021, q022, q024, q025, q030. Crashed: q023, q031, q032.
- The baseline wrote a query for all 3 trick questions (made-up `director` / `box_office` columns, a made-up age) instead of saying it can't answer.
- Heads-up: the questions were written for the big MovieLens, but this is the small one. q015, q020 and q029 have no matching data here, so their right answer is "no rows", and a query that finds nothing gets credit.
