"""#14: baseline vs. Mellea, across Granite model sizes.

baseline: one shot, no checks (same prompt as baseline.py)
mellea:   same prompt, but the SQL has to run. If it crashes, the SQLite
          error goes back to the model and it retries (up to 3 tries).
mellea+guard: same prompt, but the model may answer CANNOT_ANSWER when the
          schema can't answer; anything else must run. Fails closed (refuses)
          if no try passes. Reports correct-answer, hallucination and
          correct-refusal rates.

Usage (repo root, Ollama running, data/movielens.db built):
    python benchmark.py
    python benchmark.py --limit 3
    python benchmark.py --models granite4.1:3b

Outputs results/benchmark.json + results/benchmark.md.
"Ran" = no SQLite error. Accuracy is graded with scorer.py (#16).
    python benchmark.py --regrade   # re-grade saved results, no model needed
"""
import argparse
import json
import re
import sqlite3
import time
from pathlib import Path

import mellea
from mellea.backends.model_options import ModelOption
from mellea.stdlib.requirements import req, simple_validate
from mellea.stdlib.sampling import RepairTemplateStrategy

from baseline import SCHEMA, strip_code_fences
from scorer import is_correct
from tests.gold_sql import GOLD

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "movielens.db"
QUESTIONS = ROOT / "tests" / "questions.json"
RESULTS = ROOT / "results"
MODELS = ["granite4.1:3b", "granite4:1b"]  # 8b ran out of memory on a student laptop
LOOP_BUDGET = 3


def prompt(question):
    # same as baseline.py so the only variable is Mellea
    return f"SQLite database schema:\n{SCHEMA}\n\nWrite one SQL query that answers: {question}\nReturn only the SQL."


def run_sql(sql, limit=None):
    """Read-only run. Returns (rows, None) or (None, error)."""
    con = sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)
    try:
        cur = con.execute(sql)
        return (cur.fetchmany(limit) if limit else cur.fetchall()), None
    except sqlite3.Error as e:
        return None, str(e)
    finally:
        con.close()


def sql_runs(output):
    # the error message doubles as repair feedback for the next try
    _, err = run_sql(strip_code_fences(output), limit=5)
    return (True, "ok") if err is None else (False, f"SQL failed with: {err}. Fix the query.")


SQL_MUST_RUN = req("The SQL must run on the SQLite database.", validation_fn=simple_validate(sql_runs))


REFUSAL = "CANNOT_ANSWER"


def is_refusal(output):
    """True if the system declined to write a query (no SELECT/WITH anywhere)."""
    return re.search(r"\b(SELECT|WITH)\b", output or "", re.IGNORECASE) is None


def sql_runs_or_refuses(output):
    if output.strip().strip("`").strip() == REFUSAL:
        return True, "ok"
    return sql_runs(output)


# The guardrail: the model may refuse when the schema can't answer, and anything else must run.
CAN_REFUSE = req(
    f"If the question asks for data that is not in the schema (no matching table or column), "
    f"reply with exactly {REFUSAL} and nothing else. Never invent tables, columns or values.",
    validation_fn=simple_validate(sql_runs_or_refuses),
)


def baseline_generate(m, question):
    return strip_code_fences(m.instruct(prompt(question), strategy=None).value), 1


def mellea_generate(m, question):
    res = m.instruct(
        prompt(question),
        requirements=[SQL_MUST_RUN],
        strategy=RepairTemplateStrategy(loop_budget=LOOP_BUDGET),
        return_sampling_results=True,
    )
    final = res.value if res.success else res.sample_generations[-1].value  # last try if all failed
    return strip_code_fences(final), len(res.sample_generations)


def guarded_generate(m, question):
    """Mellea + guardrail: same prompt, may refuse, and fails closed.

    If every try in the repair loop fails validation we return a refusal
    instead of the last broken query, so the user never sees an unchecked answer.
    """
    res = m.instruct(
        prompt(question),
        requirements=[CAN_REFUSE],
        strategy=RepairTemplateStrategy(loop_budget=LOOP_BUDGET),
        return_sampling_results=True,
    )
    tries = len(res.sample_generations)
    if not res.success:
        return "", tries  # fail closed
    out = strip_code_fences(res.value)
    return ("" if out.strip("` \n") == REFUSAL else out), tries


SYSTEMS = {"baseline": baseline_generate, "mellea": mellea_generate, "mellea+guard": guarded_generate}


def evaluate(system, generate, m, model, questions):
    out = []
    for q in questions:
        t = time.time()
        try:
            sql, tries = generate(m, q["question"])
            rows, err = run_sql(sql) if not is_refusal(sql) else (None, None)
        except Exception as e:  # model blowing up counts as a crash
            sql, tries, rows, err = "", 0, None, f"generation failed: {e}"
        correct = is_correct(q["id"], rows, sql)
        out.append(dict(model=model, system=system, id=q["id"], question=q["question"], sql=sql,
                        runs=err is None, error=err, correct=correct, attempts=tries,
                        seconds=round(time.time() - t, 1)))
        out[-1]["outcome"] = outcome(out[-1])
        print(f"  [{out[-1]['outcome']:<12}] {q['id']} (tries: {tries})")
    return out


def outcome(r):
    """One label per answer, from the user's point of view.

    correct       right answer (or, for an unanswerable question, a refusal)
    refused       no query: the system said it can't answer
    crashed       the query errored, so the user sees an error, not an answer
    hallucinated  the query ran and returned an answer, but it's wrong
                  (for unanswerable questions: any query that ran is made up)
    """
    if (r.get("error") or "").startswith("generation failed"):
        return "crashed"
    if is_refusal(r["sql"]):
        return "correct" if GOLD[r["id"]] is None else "refused"
    if r["correct"]:
        return "correct"
    return "hallucinated" if r["runs"] else "crashed"


def pct(n, d):
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "n/a"


def summarize(records):
    rows = []
    for model, system in dict.fromkeys((r["model"], r["system"]) for r in records):
        g = [r for r in records if r["model"] == model and r["system"] == system]
        for r in g:
            r["outcome"] = outcome(r)
        answerable = [r for r in g if GOLD[r["id"]] is not None]
        unanswerable = [r for r in g if GOLD[r["id"]] is None]
        ran = sum(r["runs"] for r in g)
        count = lambda rs, o: sum(r["outcome"] == o for r in rs)
        rows.append(dict(
            model=model, system=system, questions=len(g), ran=ran, crashed=count(g, "crashed"),
            accuracy=f"{sum(bool(r['correct']) for r in g)}/{len(g)}",
            correct_answer_rate=pct(count(answerable, "correct"), len(answerable)),
            hallucination_rate=pct(count(g, "hallucinated"), len(g)),
            correct_refusal_rate=pct(count(unanswerable, "correct"), len(unanswerable)),
            false_refusals=count(answerable, "refused"),
            avg_attempts=round(sum(r["attempts"] for r in g) / len(g), 2),
            avg_seconds=round(sum(r["seconds"] for r in g) / len(g), 1),
        ))
    return rows


def to_markdown(summary):
    lines = ["| Model | System | Correct answers (answerable) | Hallucination rate | Correct refusals (unanswerable) "
             "| False refusals | Crashed | Overall accuracy | Avg tries | Avg sec |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {s['model']} | {s['system']} | {s['correct_answer_rate']} | {s['hallucination_rate']} | "
              f"{s['correct_refusal_rate']} | {s['false_refusals']} | {s['crashed']} | {s['accuracy']} | "
              f"{s['avg_attempts']} | {s['avg_seconds']} |" for s in summary]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="baseline vs. Mellea benchmark (#14)")
    ap.add_argument("--models", nargs="+", default=MODELS)
    ap.add_argument("--limit", type=int, help="only run the first N questions")
    ap.add_argument("--regrade", action="store_true",
                    help="re-grade results/benchmark.json with scorer.py instead of running models")
    ap.add_argument("--systems", nargs="+", default=list(SYSTEMS), choices=list(SYSTEMS),
                    help="which systems to run; results for other model/system pairs already in "
                         "results/benchmark.json are kept")
    args = ap.parse_args()
    saved = RESULTS / "benchmark.json"
    old = json.loads(saved.read_text(encoding="utf-8"))["records"] if saved.exists() else []

    if args.regrade:
        for r in old:
            rows, _ = run_sql(r["sql"]) if not is_refusal(r["sql"]) else (None, None)
            r["correct"] = is_correct(r["id"], rows, r["sql"])
        save(old)
        return

    if not DB_PATH.exists():
        raise SystemExit("data/movielens.db not found. Run: python scripts/setup_db.py")
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))[: args.limit]

    records = []
    for model in args.models:
        # temp 0 so reruns are reproducible
        m = mellea.start_session(backend_name="ollama", model_id=model,
                                 model_options={ModelOption.TEMPERATURE: 0})
        for name in args.systems:
            print(f"\n== {model} / {name} ({len(questions)} questions)")
            records += evaluate(name, SYSTEMS[name], m, model, questions)

    if args.limit:  # a partial run is a smoke test; don't overwrite the committed results
        print("\n" + to_markdown(summarize(records)))
        return
    done = {(r["model"], r["system"]) for r in records}
    save([r for r in old if (r["model"], r["system"]) not in done] + records)


def save(records):
    summary = summarize(records)
    table = to_markdown(summary)
    RESULTS.mkdir(exist_ok=True)
    records.sort(key=lambda r: (MODELS.index(r["model"]) if r["model"] in MODELS else 99,
                                list(SYSTEMS).index(r["system"]), r["id"]))
    summary = summarize(records)
    table = to_markdown(summary)
    (RESULTS / "benchmark.json").write_text(json.dumps({"summary": summary, "records": records}, indent=2),
                                            encoding="utf-8")
    (RESULTS / "benchmark.md").write_text(table + "\n", encoding="utf-8")
    print(f"\n{table}\n\nsaved to results/benchmark.json + results/benchmark.md")


if __name__ == "__main__":
    main()
