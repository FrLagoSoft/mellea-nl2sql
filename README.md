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

## Group 3: Guardrail benchmark + results write-up

Goal: show with numbers that the guardrail works. Same 32 questions, same database, same prompt, 2 Granite sizes. This adds a third system and three metrics to `benchmark.py`.

- **baseline**: one shot, no checks (#15)
- **mellea**: the SQL has to run, with up to 3 repair tries (#14)
- **mellea+guard**: the guardrail. One Mellea requirement, *"if the question asks for data that is not in the schema, reply exactly `CANNOT_ANSWER`; never invent tables, columns or values"*. Its validator accepts either `CANNOT_ANSWER` or SQL that runs. If all 3 tries fail, it **fails closed**: it refuses instead of returning the last broken query.

### Metrics

Every answer gets one label (`outcome()` in `benchmark.py`):

| Label | Meaning |
|---|---|
| correct | right rows (for q030-q032, a refusal) |
| hallucinated | the query **ran and returned an answer, but the answer is wrong**. The user can't tell it's wrong. |
| crashed | the query errored, so the user sees an error, not an answer |
| refused | no query: the system said it can't answer |

- **Correct-answer rate** = correct / 29 answerable questions
- **Hallucination rate** = hallucinated / all 32 questions
- **Correct-refusal rate** = refused / the 3 unanswerable questions (q030 user age, q031 director, q032 box office)
- **False refusals** = refused on an answerable question

### Results (Dec 1, 2026, temp 0, all 6 rows from one run)

| Model | System | Correct answers | Hallucination rate | Correct refusals | False refusals | Crashed |
|---|---|---|---|---|---|---|
| granite4.1:3b | baseline | 22/29 (76%) | 7/32 (22%) | 0/3 (0%) | 0 | 3 |
| granite4.1:3b | mellea | 23/29 (79%) | 8/32 (25%) | 0/3 (0%) | 0 | 1 |
| granite4.1:3b | **mellea+guard** | 22/29 (76%) | **5/32 (16%)** | **3/3 (100%)** | 2 | **0** |
| granite4:1b | baseline | 23/29 (79%) | 5/32 (16%) | 3/3 (100%) | 0 | 1 |
| granite4:1b | mellea | 23/29 (79%) | 7/32 (22%) | 1/3 (33%) | 0 | 1 |
| granite4:1b | **mellea+guard** | **24/29 (83%)** | **4/32 (12%)** | **3/3 (100%)** | 1 | **0** |

Full table with tries and timing: `results/benchmark.md`. Every answer and its SQL: `results/benchmark.json`.

### Why Mellea helped

- **The guard has the lowest hallucination rate on both sizes** (3b: 22% → 16%; 1b: 16% → 12%), **refused all 3 trick questions on both sizes**, and **never crashed**.
- **"Must run" on its own makes hallucinations worse.** The plain repair loop pushes the model to produce *something* that runs. A query that used to crash, which the user can see, becomes a wrong answer that looks right. Hallucinations go up on both sizes (7 → 8, 5 → 7). On the 1b, the repair loop even talked the model out of 2 correct refusals: for q031 it renamed `title` to `director`.
- **The guard fixes this by making "I can't answer" a valid output.** The model no longer has to force a query through. Invented columns (`director`, a made-up age, box office) became refusals.
- **Fail closed.** If 3 tries can't produce working SQL, the user gets a refusal instead of an error or a broken query. The 3b's 2 false refusals (q023, q027) are questions the baseline crashed on anyway, so the user loses nothing. On the 1b, the one false refusal (q021) was a hallucination in the baseline.
- **What it doesn't fix:** wrong queries that run fine (q017, q022, q024, q025 on both sizes: e.g. treating a Unix timestamp as a year). No "does it run" check can catch those. The next step would be result-level checks, like "the answer must have the right shape" or "the year must be extracted with `strftime(..., 'unixepoch')`".
- **Known limitation:** a reworded trick question can still slip through. *"What is the average age of users who rated Toy Story?"* got a query computing "days since the rating" as the age. The requirement relies on the model noticing the column doesn't exist.

### Reproduce it

From a clean clone (Python 3.11+, [Ollama](https://ollama.com) running):

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
ollama pull granite4.1:3b
ollama pull granite4:1b

python scripts/setup_db.py         # once: builds data/movielens.db
python benchmark.py                # all 3 systems x 2 models; rewrites results/
python benchmark.py --regrade      # re-score the saved results, no model needed
python benchmark.py --systems mellea+guard   # run just one system, keep the others' saved results
```

Temperature is 0, so reruns match. A separate earlier run of `mellea+guard` gave the same numbers as the table above. Time per question depends on hardware: about 1 s on a GPU desktop, 15-25 s on a CPU laptop (the #14 table above).

### Demo

```bash
python demo.py                    # one answerable question + one trick question
python demo.py "How many users rated 'Heat (1995)'?"   # ask your own
python demo.py --model granite4:1b
```

```
Q: What is the average rating of 'Toy Story (1995)'?
  [baseline    ] tries: 1
    SQL: SELECT AVG(rating) AS average_rating FROM ratings WHERE movieId = (SELECT movieId FROM movies WHERE title = 'Toy Story (1995)');
    -> rows: [(3.9209302325581397,)]
  [mellea+guard] tries: 1
    SQL: SELECT AVG(rating) FROM ratings WHERE movieId = (SELECT movieId FROM movies WHERE title = 'Toy Story (1995)');
    -> rows: [(3.9209302325581397,)]

Q: Which director has the most movies in the database?
  [baseline    ] tries: 1
    SQL: SELECT director FROM movies GROUP BY director ORDER BY COUNT(*) DESC LIMIT 1;
    -> ERROR: no such column: director
  [mellea+guard] tries: 1
    -> refused: the database can't answer this (no query run)
```
