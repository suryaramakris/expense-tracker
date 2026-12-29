import sqlite3

import pytest
from werkzeug.security import check_password_hash

import database.db as db


VALID = {"name": "Priya Sharma", "email": "priya@example.com", "password": "secret123"}
DUP_MSG = "An account with this email already exists."


def count_users():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


def count_expenses():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    finally:
        conn.close()


def fetch_user(email):
    conn = db.get_db()
    try:
        return conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    finally:
        conn.close()


# ------------------------------------------------------------------ #
# Helpers in database/db.py                                           #
# ------------------------------------------------------------------ #

def test_create_user_inserts_row(tmp_db):
    uid = db.create_user("A", "a@x.com", "hash")
    assert isinstance(uid, int)
    row = fetch_user("a@x.com")
    assert row["name"] == "A"
    assert row["password_hash"] == "hash"


def test_create_user_duplicate_email_raises(tmp_db):
    db.create_user("A", "a@x.com", "hash")
    with pytest.raises(sqlite3.IntegrityError):
        db.create_user("B", "a@x.com", "hash2")


def test_get_user_by_email_found(tmp_db):
    db.create_user("A", "a@x.com", "hash")
    assert db.get_user_by_email("a@x.com")["name"] == "A"


def test_get_user_by_email_not_found(tmp_db):
    assert db.get_user_by_email("nobody@x.com") is None


def test_get_user_by_email_is_case_sensitive(tmp_db):
    db.create_user("A", "a@x.com", "hash")
    assert db.get_user_by_email("A@X.com") is None


# ------------------------------------------------------------------ #
# validate_registration                                               #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "name, email, password, expected",
    [
        ("", "a@b.co", "password", "Full name is required."),
        ("x" * 101, "a@b.co", "password", "Full name must be 100 characters or fewer."),
        ("A", "", "password", "Email address is required."),
        ("A", "a@b", "password", "Please enter a valid email address."),
        ("A", "a b@c.com", "password", "Please enter a valid email address."),
        ("A", "@c.com", "password", "Please enter a valid email address."),
        ("A", "x" * 250 + "@b.com", "password", "Please enter a valid email address."),  # 256 chars
        ("A", "a@b.co", "", "Password is required."),
        ("A", "a@b.co", "1234567", "Password must be at least 8 characters."),
        ("A", "a@b.co", "x" * 129, "Password must be 128 characters or fewer."),
    ],
)
def test_validate_registration_rejects(tmp_db, name, email, password, expected):
    from app import validate_registration

    assert validate_registration(name, email, password) == expected


@pytest.mark.parametrize(
    "name, email, password",
    [
        ("A", "a@b.c", "12345678"),                       # minimal valid email, min password
        ("x" * 100, "a@b.co", "x" * 128),                 # max name and password
        ("A", "y" * 248 + "@b.com", "password"),          # 254-character email (valid)
        ("Priyā Nair", "a@b.co", "password"),             # non-ASCII name
    ],
)
def test_validate_registration_accepts(tmp_db, name, email, password):
    from app import validate_registration

    assert validate_registration(name, email, password) is None


def test_validate_registration_email_boundary_255_is_invalid(tmp_db):
    from app import validate_registration

    email = "y" * 249 + "@b.com"  # 255 characters
    assert len(email) == 255
    assert validate_registration("A", email, "password") == "Please enter a valid email address."


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

def test_get_renders_form(client):
    resp = client.get("/register")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Create your account" in body
    assert 'name="email"' in body


def test_successful_register_redirects_and_inserts(client):
    before = count_users()
    resp = client.post("/register", data=VALID)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    assert count_users() == before + 1


def test_stored_hash_verifies_and_is_pbkdf2(client):
    client.post("/register", data=VALID)
    row = fetch_user(VALID["email"])
    assert row["password_hash"].startswith("pbkdf2:sha256:")
    assert check_password_hash(row["password_hash"], VALID["password"])
    assert VALID["password"] not in row["password_hash"]


def test_empty_name_returns_400_and_no_insert(client):
    before = count_users()
    resp = client.post("/register", data={**VALID, "name": "   "})
    assert resp.status_code == 400
    assert "Full name is required." in resp.get_data(as_text=True)
    assert count_users() == before


def test_malformed_email_returns_400(client):
    resp = client.post("/register", data={**VALID, "email": "not-an-email"})
    assert resp.status_code == 400
    assert "Please enter a valid email address." in resp.get_data(as_text=True)


def test_short_password_returns_400_and_no_insert(client):
    before = count_users()
    resp = client.post("/register", data={**VALID, "password": "1234567"})
    assert resp.status_code == 400
    assert "at least 8 characters" in resp.get_data(as_text=True)
    assert count_users() == before


def test_error_prefills_name_and_email_but_not_password(client):
    resp = client.post("/register", data={**VALID, "password": "short"})
    body = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert 'value="Priya Sharma"' in body
    assert 'value="priya@example.com"' in body
    assert "short" not in body
    # The password input must not carry a value attribute.
    password_tag = body.split('id="password"', 1)[1].split(">", 1)[0]
    assert "value=" not in password_tag


def test_duplicate_email_returns_409(client):
    db.seed_db()
    before = count_users()
    resp = client.post("/register", data={**VALID, "email": "demo@spendly.com"})
    assert resp.status_code == 409
    assert DUP_MSG in resp.get_data(as_text=True)
    assert count_users() == before
    assert fetch_user("demo@spendly.com")["name"] == "Demo User"


def test_duplicate_email_uppercase_returns_409(client):
    db.seed_db()
    resp = client.post("/register", data={**VALID, "email": "DEMO@SPENDLY.COM"})
    assert resp.status_code == 409


def test_email_is_trimmed_and_lowercased(client):
    resp = client.post("/register", data={**VALID, "email": "  New@Example.com  "})
    assert resp.status_code == 302
    assert fetch_user("new@example.com") is not None


def test_missing_fields_return_400(client):
    resp = client.post("/register", data={})
    assert resp.status_code == 400


def test_race_on_duplicate_email_returns_409(client, monkeypatch):
    # Simulate: the lookup sees no user, but the insert hits the UNIQUE constraint.
    db.create_user("Existing", VALID["email"], "hash")
    import app as app_module

    monkeypatch.setattr(app_module, "get_user_by_email", lambda email: None)
    resp = client.post("/register", data=VALID)
    assert resp.status_code == 409
    assert DUP_MSG in resp.get_data(as_text=True)


# ------------------------------------------------------------------ #
# Seeding                                                             #
# ------------------------------------------------------------------ #

def test_seed_db_is_idempotent(tmp_db):
    db.seed_db()
    db.seed_db()
    assert count_users() == 1
    assert count_expenses() == 8
