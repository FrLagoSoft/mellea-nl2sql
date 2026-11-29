"""#16: grade the baseline's saved SQL (results/baseline_sql.json) with scorer.py.

    python run_baseline.py     # writes results/baseline_sql.json (needs Ollama)
    python score_baseline.py   # grades it, no model needed

Writes results/baseline_score.json and prints accuracy + failure rate.
To generate and grade in one go instead: scorer.score(baseline.generate_sql).
"""
import json

from scorer import ROOT, is_correct, run_sql, summarize

IN = ROOT / "results" / "baseline_sql.json"
OUT = ROOT / "results" / "baseline_score.json"


def main() -> None:
    records = []
    for r in json.loads(IN.read_text()):
        rows, error = run_sql(r["sql"])
        ok = is_correct(r["id"], rows, r["sql"])
        records.append(dict(id=r["id"], question=r["question"], sql=r["sql"],
                            crashed=error is not None, error=error, correct=ok))
        print(f"  [{'right' if ok else 'crash' if error else 'wrong'}] {r['id']} {r['question']}")
    s = summarize(records)
    OUT.write_text(json.dumps(s, indent=2) + "\n")
    print(f"\nAccuracy: {s['correct']}/{s['questions']} ({s['accuracy']}%)")
    print(f"Failure rate: {s['crashed']}/{s['questions']} crashed ({s['failure_rate']}%)")


if __name__ == "__main__":
    main()
