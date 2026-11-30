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

## Group 3: Benchmark (issue #14)

Baseline vs. Mellea on 2 Granite sizes, same 32 questions, same DB.

- **baseline**: one shot, no checks (`baseline.py`)
- **mellea**: same prompt, but the SQL has to run. If it crashes, the error goes back to the model and it retries (up to 3 tries)

### Run it

```bash
python benchmark.py --models granite4.1:3b granite4:1b
python benchmark.py --limit 3   # quick test
```

Saves `results/benchmark.json` + `results/benchmark.md`.

### Results (Nov 27, 2026, temp 0, CPU laptop)

| Model | System | Ran | Crashed | Accuracy | Avg tries | Avg sec |
|---|---|---|---|---|---|---|
| granite4.1:3b | baseline | 28/32 | 4 | 22/32 (69%) | 1.0 | 18.2 |
| granite4.1:3b | mellea | **30/32** | **2** | **24/32 (75%)** | 1.16 | 13.8 |
| granite4:1b | baseline | 29/32 | 3 | 26/32 (81%) | 1.0 | 26.8 |
| granite4:1b | mellea | 29/32 | 3 | 26/32 (81%) | 1.19 | 14.2 |

Accuracy is graded with `scorer.py` and the answer key from #16 (`python benchmark.py --regrade` re-grades the saved results without running the models).

### Why Mellea helped

- **Mellea raised accuracy on the 3b model (22 → 24). On the 1b it stayed the same (26 → 26).**
- **3b: crashes cut in half (4 → 2).** It got the SQLite error back and fixed its own SQL (q023 and q027 went from wrong to right).
- **1b: same crash count and same score.** Mellea fixed q016 (the first try was wrong), but on q030 it made up a user's age inside a sentence ("The SQL query to find the age of user 42 is: SELECT AVG(rating) AS age ..."), so one gain and one loss.
- *Grading fix (Nov 30):* the scorer first counted that q030 answer as "refused" because the text didn't start with `SELECT`. It now counts any `SELECT` in the answer as an attempt. Re-graded with `python benchmark.py --regrade` (no models rerun); only that one answer changed (1b mellea 27 → 26).
- *Why the 3b baseline here (22 right, 4 crashed) differs from the #16 section above (23 right, 3 crashed):* they are two separate runs (Nov 27 and Nov 28). The model can write slightly different SQL each time it runs, so the counts move by about one question. This table compares baseline and Mellea from the same run.
- **Why 1b beats 3b overall:** the 1b model said "I can't answer that" on the 3 trick questions (q030-q032) in the baseline, which is the right answer. The 3b model made up a `director` column, a `boxOfficeRevenue` column and a user's age. Mellea's check here is only "the SQL must run", so it can't fix made-up answers; a requirement like "only use columns in the schema" would be the next step.
- **Takeaway:** Mellea's retry loop fixes queries that crash, on both model sizes. It doesn't catch queries that run but answer the wrong thing.

### Notes

- granite4.1:8b ran out of memory on a student laptop, so we used Granite 4.0 1b as the small model.
- The Mellea side is our own validate + repair loop. Swap in Group 4's (#12/#13) when it merges.
