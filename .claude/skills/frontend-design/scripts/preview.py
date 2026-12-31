"""Run Spendly against a throwaway database, for looking at pages while designing.

Usage, from the project root:
    venv/bin/python .claude/skills/frontend-design/scripts/preview.py [--port 5002]

spendly.db is never touched. Three accounts, all with the password demo123:
    demo@spendly.com    the app's own seed data
    empty@spendly.com   no expenses, for empty states
    heavy@spendly.com   300 expenses, a long name, long text and large amounts
Templates and CSS reload on refresh. Restart after changing Python files.
"""
import argparse
import random
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CATEGORIES = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]


def add_preview_users(db, password_hash):
    db.create_user("New User", "empty@spendly.com", password_hash)
    uid = db.create_user(
        "Venkatanarasimharajuvaripeta Lakshminarayana Subramaniam",
        "heavy@spendly.com", password_hash)

    rng = random.Random(7)  # fixed, so screenshots can be compared between runs
    today = date.today()
    rows = [(uid, round(rng.uniform(20, 9000), 2), rng.choice(CATEGORIES),
             (today - timedelta(days=rng.randrange(365))).isoformat(),
             rng.choice(["Groceries", "Cab home", "Dinner with the team", None]))
            for _ in range(298)]
    rows.append((uid, 1234567.89, "Bills", today.isoformat(), "Annual rent, paid in advance"))
    rows.append((uid, 450, "Other", today.isoformat(),
                 "A very long description that keeps going to show how the layout copes " * 2))

    conn = db.get_db()
    try:
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)", rows)
        conn.commit()
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Preview Spendly with throwaway data.")
    parser.add_argument("--port", type=int, default=5002)
    args = parser.parse_args()

    sys.path.insert(0, str(ROOT))
    from werkzeug.security import generate_password_hash

    import database.db as db

    with tempfile.TemporaryDirectory() as tmp:
        # app.py creates and seeds the database on import, so redirect it first.
        db.DB_PATH = str(Path(tmp) / "preview.db")
        from app import app
        add_preview_users(db, generate_password_hash("demo123", method="pbkdf2:sha256"))
        app.run(debug=True, use_reloader=False, port=args.port)


if __name__ == "__main__":
    main()
