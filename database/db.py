import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spendly.db")


def get_db():
    """Return a SQLite connection with row_factory and foreign keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables if they don't already exist."""
    conn = get_db()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id),
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                description TEXT,
                created_at  TEXT DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_expenses_user_date
                ON expenses (user_id, date);
            """
        )
        conn.commit()
    finally:
        conn.close()


def seed_db():
    """Insert demo data once. No-op if users already exist."""
    conn = get_db()
    try:
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            return

        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (
                "Demo User",
                "demo@spendly.com",
                generate_password_hash("demo123", method="pbkdf2:sha256"),
            ),
        )
        uid = cur.lastrowid

        today = date.today()

        def d(day):
            return today.replace(day=day).isoformat()

        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (uid, 12.50, "Food", d(1), "Lunch"),
                (uid, 45.00, "Transport", d(3), "Monthly bus pass"),
                (uid, 120.00, "Bills", d(5), "Electricity"),
                (uid, 30.00, "Health", d(8), "Pharmacy"),
                (uid, 25.00, "Entertainment", d(12), "Movie night"),
                (uid, 60.75, "Shopping", d(15), "Clothes"),
                (uid, 8.20, "Food", d(18), "Coffee and snack"),
                (uid, 15.00, "Other", d(20), "Miscellaneous"),
            ],
        )
        conn.commit()
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the users row whose email matches exactly, or None.
    Expects an already-normalized (trimmed, lowercase) email."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Return id, name, email, created_at for the user, or None.
    password_hash is deliberately not selected."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def _date_conditions(start, end):
    """Return (sql, params) limiting `date` to start..end inclusive.
    Either may be None for no limit. The sql is built from fixed text only."""
    sql, params = "", []
    if start is not None:
        sql += " AND date >= ?"
        params.append(start)
    if end is not None:
        sql += " AND date <= ?"
        params.append(end)
    return sql, params


def get_category_totals(user_id, start=None, end=None):
    """Return one dict per category for this user: category, total, count.
    Optionally limited to start..end (YYYY-MM-DD, inclusive). Sorted by total
    descending, then category ascending. Empty list if none."""
    date_sql, date_params = _date_conditions(start, end)
    conn = get_db()
    try:
        rows = conn.execute(
            f"""
            SELECT category, SUM(amount) AS total, COUNT(*) AS count
            FROM expenses
            WHERE user_id = ?{date_sql}
            GROUP BY category
            ORDER BY total DESC, category ASC
            """,
            [user_id, *date_params],
        ).fetchall()
        return [
            {"category": r["category"], "total": round(r["total"], 2), "count": r["count"]}
            for r in rows
        ]
    finally:
        conn.close()


def get_recent_expenses(user_id, limit, start=None, end=None):
    """Return up to `limit` expense rows for this user, newest first.
    Optionally limited to start..end (YYYY-MM-DD, inclusive)."""
    date_sql, date_params = _date_conditions(start, end)
    conn = get_db()
    try:
        return conn.execute(
            f"""
            SELECT id, amount, category, date, description
            FROM expenses
            WHERE user_id = ?{date_sql}
            ORDER BY date DESC, id DESC
            LIMIT ?
            """,
            [user_id, *date_params, limit],
        ).fetchall()
    finally:
        conn.close()


def create_expense(user_id, amount, category, date, description):
    """Insert one expense for user_id and return its new id."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_expense_for_user(user_id, expense_id):
    """Return id, amount, category, date, description for this expense if it
    belongs to user_id, else None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, amount, category, date, description FROM expenses "
            "WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def update_expense(user_id, expense_id, amount, category, date, description):
    """Update one expense owned by user_id. Return True if a row changed."""
    conn = get_db()
    try:
        cur = conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
            "WHERE id = ? AND user_id = ?",
            (amount, category, date, description, expense_id, user_id),
        )
        conn.commit()
        return cur.rowcount == 1
    finally:
        conn.close()


def create_user(name, email, password_hash):
    """Insert one user and return its new id.
    Raises sqlite3.IntegrityError if the email already exists."""
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, password_hash),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()
