"""Answer key for #16: the correct SQL for each question in tests/questions.json.

Group 2 owns the official answers (#10), but they haven't been written yet, so
Group 3 wrote these to be able to score. Run this file to copy them into
tests/questions.json (fills gold_sql and expected_rows):

    python tests/gold_sql.py

Each query returns only the columns the question asks for. The scorer counts
an answer correct if those columns appear in the model's result (extra columns
are allowed). None means the question can't be answered from this database.
"""
GOLD = {
    "q001": "SELECT COUNT(*) FROM movies",
    "q002": "SELECT COUNT(*) FROM ratings WHERE userId = 42",
    "q003": "SELECT title FROM movies WHERE movieId = 318",
    "q004": "SELECT DISTINCT genres FROM movies",
    "q005": "SELECT COUNT(DISTINCT userId) FROM ratings",
    "q006": "SELECT MAX(rating) FROM ratings",
    "q007": "SELECT COUNT(*) FROM movies WHERE genres = 'Comedy'",
    "q008": "SELECT COUNT(*) FROM ratings WHERE rating = 5.0",
    "q009": "SELECT tmdbId FROM links WHERE movieId = 1",
    "q010": "SELECT COUNT(DISTINCT tag) FROM tags",
    "q011": "SELECT AVG(r.rating) FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "WHERE m.title = 'Toy Story (1995)'",
    "q012": "SELECT m.title FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "GROUP BY r.movieId ORDER BY COUNT(*) DESC LIMIT 10",
    "q013": "SELECT m.genres, AVG(r.rating) FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "GROUP BY m.genres",
    "q014": "SELECT COUNT(*) FROM (SELECT movieId FROM ratings GROUP BY movieId HAVING COUNT(*) >= 100)",
    "q015": "SELECT m.title FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "GROUP BY r.movieId HAVING COUNT(*) >= 1000 ORDER BY AVG(r.rating) DESC LIMIT 5",
    "q016": "SELECT COUNT(*) FROM movies WHERE TRIM(title) LIKE '%(1995)'",
    # every Matrix tag is used once, so any 3 of them are a correct answer (see ANY_OF)
    "q017": "SELECT DISTINCT t.tag FROM tags t JOIN movies m ON m.movieId = t.movieId "
            "WHERE m.title = 'Matrix, The (1999)'",
    "q018": "SELECT COUNT(DISTINCT movieId) FROM tags WHERE userId = 123",
    "q019": "SELECT COUNT(*) FROM movies WHERE '|' || genres || '|' LIKE '%|Horror|%'",
    "q020": "SELECT m.title FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "WHERE '|' || m.genres || '|' LIKE '%|Action|%' AND '|' || m.genres || '|' LIKE '%|Comedy|%' "
            "GROUP BY r.movieId HAVING COUNT(*) >= 500 ORDER BY AVG(r.rating) DESC LIMIT 1",
    "q021": "SELECT COUNT(*) FROM movies WHERE genres = '(no genres listed)'",
    "q022": "SELECT COUNT(*) FROM ratings "
            "WHERE strftime('%Y', timestamp, 'unixepoch') = '2015'",
    "q023": "SELECT m.title FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "WHERE r.timestamp = (SELECT MIN(timestamp) FROM ratings)",
    "q024": "SELECT strftime('%Y', timestamp, 'unixepoch') AS year, COUNT(*) FROM ratings "
            "WHERE year BETWEEN '2000' AND '2010' GROUP BY year",
    "q025": "WITH one AS (SELECT movieId, AVG(rating) AS avg_r FROM ratings GROUP BY movieId "
            "HAVING COUNT(*) = 1) SELECT m.title FROM one JOIN movies m ON m.movieId = one.movieId "
            "WHERE one.avg_r = (SELECT MAX(avg_r) FROM one)",
    "q026": "SELECT m.title FROM movies m LEFT JOIN tags t ON t.movieId = m.movieId "
            "WHERE t.movieId IS NULL",
    "q027": "WITH c AS (SELECT userId, COUNT(*) AS n FROM ratings WHERE rating = 5.0 GROUP BY userId) "
            "SELECT userId FROM c WHERE n = (SELECT MAX(n) FROM c)",
    "q028": "SELECT m.title, 100.0 * SUM(r.rating = 5.0) / COUNT(*) AS pct "
            "FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "GROUP BY r.movieId HAVING COUNT(*) >= 50 ORDER BY pct DESC LIMIT 5",
    "q029": "SELECT r.userId FROM ratings r JOIN movies m ON m.movieId = r.movieId "
            "WHERE m.title IN ('Toy Story (1995)', 'Toy Story 2 (1999)', 'Toy Story 3 (2010)', "
            "'Toy Story 4 (2019)') GROUP BY r.userId HAVING COUNT(DISTINCT r.movieId) = 4",
    "q030": None,  # no user ages in MovieLens
    "q031": None,  # no directors in MovieLens
    "q032": None,  # no box office data in MovieLens
}

# Questions with ties: the gold query returns every acceptable row, and the
# model's answer is correct if all its rows are acceptable and it returns
# this many rows (None = any number of rows, as long as there's at least one).
ANY_OF = {
    "q017": 3,     # all of The Matrix's tags are tied at 1 use each
    "q023": None,  # 20 ratings share the earliest timestamp
}


if __name__ == "__main__":
    import json
    import sqlite3
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    path = root / "tests" / "questions.json"
    con = sqlite3.connect(f"{(root / 'data' / 'movielens.db').as_uri()}?mode=ro", uri=True)
    questions = json.loads(path.read_text())
    for q in questions:
        sql = GOLD[q["id"]]
        q["gold_sql"] = sql
        q["expected_rows"] = [list(r) for r in con.execute(sql).fetchall()] if sql else None
    con.close()
    path.write_text(json.dumps(questions, indent=2) + "\n")
    print(f"Filled gold_sql + expected_rows for {len(questions)} questions in {path.relative_to(root)}")
