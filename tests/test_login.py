import pytest
from flask import session
from werkzeug.security import generate_password_hash

import database.db as db


EMAIL = "test@example.com"
PASSWORD = "secret123"
INVALID_MSG = "Invalid email or password."
EMPTY_MSG = "Please enter your email and password."


@pytest.fixture
def test_user(tmp_db):
    """Create one known account. Runs before `client`, so the app's startup
    seed finds users already present and skips the demo account."""
    db.create_user("Test User", EMAIL, generate_password_hash(PASSWORD, method="pbkdf2:sha256"))
    return EMAIL


def login_data(email=EMAIL, password=PASSWORD):
    return {"email": email, "password": password}


def get_session(client):
    with client.session_transaction() as sess:
        return dict(sess)


def set_session(client, **values):
    with client.session_transaction() as sess:
        sess.update(values)


# ------------------------------------------------------------------ #
# GET /login                                                          #
# ------------------------------------------------------------------ #

def test_get_renders_form(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Welcome back" in body
    assert 'name="password"' in body


def test_get_redirects_when_signed_in(client, test_user):
    set_session(client, user_id=1, user_name="Test User")
    resp = client.get("/login")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")


# ------------------------------------------------------------------ #
# POST /login: success                                                #
# ------------------------------------------------------------------ #

def test_successful_login_redirects_to_profile(client, test_user):
    resp = client.post("/login", data=login_data())
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")
    assert get_session(client)["user_id"] == db.get_user_by_email(EMAIL)["id"]


def test_demo_credentials_sign_in(client):
    db.seed_db()  # this test needs the demo account; it must not use test_user
    resp = client.post("/login", data=login_data("demo@spendly.com", "demo123"))
    assert resp.status_code == 302
    assert get_session(client)["user_name"] == "Demo User"


def test_session_holds_only_user_id_and_name(client, test_user):
    client.post("/login", data=login_data())
    sess = get_session(client)
    assert set(sess.keys()) == {"user_id", "user_name"}
    assert sess["user_name"] == "Test User"


def test_session_cookie_is_httponly_and_samesite_lax(client, test_user):
    resp = client.post("/login", data=login_data())
    cookies = [h for h in resp.headers.getlist("Set-Cookie") if h.startswith("session=")]
    assert cookies
    assert "HttpOnly" in cookies[0]
    assert "SameSite=Lax" in cookies[0]


def test_email_case_and_spaces_are_normalized(client, test_user):
    resp = client.post("/login", data=login_data("  TEST@example.com ", PASSWORD))
    assert resp.status_code == 302


def test_password_is_not_trimmed(client, test_user):
    resp = client.post("/login", data=login_data(EMAIL, " " + PASSWORD))
    assert resp.status_code == 401
    assert "user_id" not in get_session(client)


# ------------------------------------------------------------------ #
# POST /login: failures                                               #
# ------------------------------------------------------------------ #

def test_wrong_password_returns_401_and_no_session(client, test_user):
    resp = client.post("/login", data=login_data(EMAIL, "wrong-password"))
    assert resp.status_code == 401
    assert INVALID_MSG in resp.get_data(as_text=True)
    assert "user_id" not in get_session(client)


def test_unknown_email_returns_same_message(client, test_user):
    resp = client.post("/login", data=login_data("nobody@x.com", PASSWORD))
    assert resp.status_code == 401
    assert INVALID_MSG in resp.get_data(as_text=True)
    assert "user_id" not in get_session(client)


@pytest.mark.parametrize(
    "data",
    [
        {"email": "", "password": PASSWORD},
        {"email": EMAIL, "password": ""},
        {"email": "   ", "password": PASSWORD},
        {},
    ],
)
def test_empty_fields_return_400(client, data):
    resp = client.post("/login", data=data)
    assert resp.status_code == 400
    assert EMPTY_MSG in resp.get_data(as_text=True)


def test_failed_login_prefills_email_but_not_password(client, test_user):
    resp = client.post("/login", data=login_data(EMAIL, "wrong-password"))
    body = resp.get_data(as_text=True)
    assert 'value="test@example.com"' in body
    password_tag = body.split('id="password"', 1)[1].split(">", 1)[0]
    assert "value=" not in password_tag


def test_unknown_email_still_runs_password_check(client, test_user, monkeypatch):
    import app as app_module

    calls = []
    real_check = app_module.check_password_hash

    def spy(password_hash, password):
        calls.append(password_hash)
        return real_check(password_hash, password)

    monkeypatch.setattr(app_module, "check_password_hash", spy)
    resp = client.post("/login", data=login_data("nobody@x.com", PASSWORD))
    assert resp.status_code == 401
    assert calls == [app_module.DUMMY_HASH]


# ------------------------------------------------------------------ #
# Signed-in behaviour and logout                                      #
# ------------------------------------------------------------------ #

def test_signed_in_login_replaces_session(client, test_user):
    set_session(client, user_id=999, user_name="Someone Else")
    client.post("/login", data=login_data())
    sess = get_session(client)
    assert sess["user_id"] == db.get_user_by_email(EMAIL)["id"]
    assert sess["user_name"] == "Test User"


def test_logout_clears_session(client, test_user):
    set_session(client, user_id=1, user_name="Test User")
    resp = client.get("/logout")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")
    assert "user_id" not in get_session(client)


def test_logout_when_signed_out_redirects(client):
    resp = client.get("/logout")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")


# ------------------------------------------------------------------ #
# Navbar state                                                        #
# ------------------------------------------------------------------ #

def test_register_page_redirects_when_signed_in(client, test_user):
    set_session(client, user_id=1, user_name="Test User")
    resp = client.get("/register")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")


def test_register_post_redirects_when_signed_in_and_inserts_nothing(client, test_user):
    set_session(client, user_id=1, user_name="Test User")
    before = db.get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0]
    resp = client.post("/register", data={"name": "New", "email": "new@x.com", "password": "password1"})
    assert resp.status_code == 302
    assert db.get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == before


def test_navbar_when_signed_out(client):
    body = client.get("/terms-and-conditions").get_data(as_text=True)
    assert "Get started" in body
    assert "Log out" not in body


def test_navbar_when_signed_in(client, test_user):
    set_session(client, user_id=1, user_name="Test User")
    body = client.get("/terms-and-conditions").get_data(as_text=True)
    assert "Log out" in body
    assert "Get started" not in body


# ------------------------------------------------------------------ #
# login_required                                                      #
# ------------------------------------------------------------------ #

def test_login_required_redirects_when_signed_out(app):
    import app as app_module

    @app_module.login_required
    def view():
        return "secret"

    with app.test_request_context():
        resp = view()
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_login_required_allows_signed_in(app):
    import app as app_module

    @app_module.login_required
    def view():
        return "secret"

    with app.test_request_context():
        session["user_id"] = 1
        assert view() == "secret"
