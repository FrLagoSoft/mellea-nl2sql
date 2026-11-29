"""Issue #15: Plain-prompt SQL generator (no validation).

The "before" version: ask the model once, return whatever SQL it writes.
No checks, no retries. Mellea's checking is added later by Group 4.
"""
import re
import sqlite3
from pathlib import Path

import mellea

m = mellea.start_session(backend_name="ollama", model_id="granite4.1:3b")

DB_PATH = Path(__file__).resolve().parent / "data" / "movielens.db"


def get_schema(db_path: Path = DB_PATH) -> str:
    """Read the CREATE TABLE statements straight from the database file.

    Group 4's Mellea version does the same (get_database_schema in their
    query_generation.py), so the baseline and the Mellea version are always
    told about exactly the same tables, whichever database the class uses.
    """
    if not db_path.exists():
        raise SystemExit("data/movielens.db not found. Run: python scripts/setup_db.py")
    con = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "SELECT sql FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    finally:
        con.close()
    return "\n\n".join(sql for (sql,) in rows if sql)


SCHEMA = get_schema()


def generate_sql(question: str) -> str:
    prompt = (
        f"SQLite database schema:\n{SCHEMA}\n\n"
        f"Write one SQL query that answers: {question}\n"
        "Return only the SQL."
    )
    # strategy=None means no checking and no retries
    answer = m.instruct(prompt, strategy=None).value
    return strip_code_fences(answer)


def strip_code_fences(text: str) -> str:
    """Remove Markdown ```sql ... ``` wrappers if the model added them.

    This is cleanup, not validation: the SQL itself is never checked or changed.
    """
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    return (match.group(1) if match else text).strip()


if __name__ == "__main__":
    print(generate_sql("What is the average rating of 'Toy Story (1995)'?"))
