"""#16: score generated SQL against the answer key.

score(generate_fn) runs every question in tests/questions.json through
generate_fn(question) -> sql, runs that SQL, and compares the result with the
answer key in tests/gold_sql.py. Returns accuracy and failure rate.

Group 2 owns the official scorer (#11); this one uses the same idea so it can
be swapped out later without changing anything else.

Rules (kept simple on purpose):
- correct: the columns the answer key returns all appear in the model's result,
  with the same rows (row order doesn't matter, extra columns are allowed,
  numbers are compared to 2 decimal places)
- failure: the SQL threw an error (crash)
- unanswerable questions (gold is None): correct only if the model doesn't
  return a query, since there's nothing in the database to answer them with
"""
import re
import json
import sqlite3
from collections import Counter
from pathlib import Path

from tests.gold_sql import ANY_OF, GOLD

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "movielens.db"
QUESTIONS = ROOT / "tests" / "questions.json"


def run_sql(sql):
    """Run read-only. Returns (rows, None) or (None, error message)."""
    con = sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)
    try:
        return con.execute(sql).fetchall(), None
    except (sqlite3.Error, sqlite3.Warning, ValueError) as e:
        return None, str(e)
    finally:
        con.close()


def _norm(value):
    return round(value, 2) if isinstance(value, float) else value


def _columns(rows):
    """Rows -> list of columns, each a sorted-insensitive multiset of values."""
    width = len(rows[0]) if rows else 0
    return [Counter(_norm(r[i]) for r in rows) for i in range(width)]


def is_correct(qid, rows, sql=""):
    gold_sql = GOLD[qid]
    if gold_sql is None:  # unanswerable: right answer is "no query"
        # A query hidden inside a sentence ("The SQL query is: SELECT ...") still counts as an attempt.
        return re.search(r"\b(SELECT|WITH)\b", sql) is None
    if rows is None:
        return False
    gold, _ = run_sql(gold_sql)
    if qid in ANY_OF:
        need = ANY_OF[qid]
        allowed = {tuple(_norm(v) for v in g) for g in gold}
        if not rows or (need is not None and len(rows) != need):
            return False
        # every returned row must contain an acceptable answer in some column
        return all(any((_norm(v),) in allowed for v in r) for r in rows)
    if len(rows) != len(gold):
        return False
    if not gold:
        return True
    # each gold column must match some column of the result (as a multiset of values)
    predicted = _columns(rows)
    for col in _columns(gold):
        if col not in predicted:
            return False
        predicted.remove(col)
    return True


def score(generate_fn, questions=None, verbose=True):
    """Run generate_fn on every question and grade it. Returns a summary dict."""
    questions = questions or json.loads(QUESTIONS.read_text())
    records = []
    for q in questions:
        sql = generate_fn(q["question"])
        rows, error = run_sql(sql)
        ok = is_correct(q["id"], rows, sql)
        records.append(dict(id=q["id"], question=q["question"], sql=sql,
                            crashed=error is not None, error=error, correct=ok))
        if verbose:
            print(f"  [{'right' if ok else 'crash' if error else 'wrong'}] {q['id']}")
    return summarize(records)


def summarize(records):
    n = len(records)
    right = sum(r["correct"] for r in records)
    crashed = sum(r["crashed"] for r in records)
    return dict(questions=n, correct=right, crashed=crashed,
                accuracy=round(100 * right / n, 1), failure_rate=round(100 * crashed / n, 1),
                records=records)
