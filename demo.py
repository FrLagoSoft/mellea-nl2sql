"""Demo: the same question through the plain baseline and through Mellea + guardrail.

Run from the repo root (Ollama running, data/movielens.db built):
    python demo.py                                  # two built-in questions
    python demo.py "How many movies are tagged 'funny'?"
    python demo.py --model granite4:1b

The built-in questions come from tests/questions.json. The first is
answerable; the second asks for directors, which MovieLens doesn't have.
The baseline invents a `director` column; the guarded Mellea version refuses.
"""
import argparse

import mellea
from mellea.backends.model_options import ModelOption

from benchmark import DB_PATH, baseline_generate, guarded_generate, is_refusal, run_sql

QUESTIONS = [
    "What is the average rating of 'Toy Story (1995)'?",
    "Which director has the most movies in the database?",
]


def show(label, generate, m, question):
    sql, tries = generate(m, question)
    print(f"\n  [{label}] tries: {tries}")
    if is_refusal(sql):
        print("    -> refused: the database can't answer this (no query run)")
        return
    print("    SQL: " + " ".join(sql.split()))
    rows, err = run_sql(sql, limit=5)
    print(f"    -> ERROR: {err}" if err else f"    -> rows: {rows}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("questions", nargs="*", default=QUESTIONS)
    ap.add_argument("--model", default="granite4.1:3b")
    args = ap.parse_args()
    if not DB_PATH.exists():
        raise SystemExit("data/movielens.db not found. Run: python scripts/setup_db.py")

    m = mellea.start_session(backend_name="ollama", model_id=args.model,
                             model_options={ModelOption.TEMPERATURE: 0})
    for q in args.questions:
        print(f"\nQ: {q}")
        show("baseline    ", baseline_generate, m, q)
        show("mellea+guard", guarded_generate, m, q)


if __name__ == "__main__":
    main()
