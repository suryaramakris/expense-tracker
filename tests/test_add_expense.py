from datetime import date, timedelta
from decimal import Decimal

import pytest
from werkzeug.security import generate_password_hash

import database.db as db


@pytest.fixture
def app_mod(tmp_db):
    """Import app.py after tmp_db has patched DB_PATH (see conftest.py)."""
    import app as module
    return module


@pytest.fixture
def user_a(tmp_db):
    return db.create_user("Asha Rao", "asha@example.com",
                          generate_password_hash("secret123", method="pbkdf2:sha256"))


@pytest.fixture
def user_b(tmp_db):
    return db.create_user("Bala Nair", "bala@example.com",
                          generate_password_hash("secret123", method="pbkdf2:sha256"))


def sign_in(client, user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = "Test"


def all_expenses():
    conn = db.get_db()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT user_id, amount, category, date, description FROM expenses ORDER BY id"
        ).fetchall()]
    finally:
        conn.close()


def valid_form(**overrides):
    data = {
        "amount": "250",
        "category": "Food",
        "date": date.today().isoformat(),
        "description": "Lunch with team",
    }
    data.update(overrides)
    return data


# ------------------------------------------------------------------ #
# validate_expense                                                    #
# ------------------------------------------------------------------ #

def test_valid_expense_returns_decimal(app_mod):
    today = date.today().isoformat()
    assert app_mod.validate_expense("250", "Food", today, "Lunch") == (Decimal("250"), None)


@pytest.mark.parametrize("amount", ["0.01", "1000000", "1000000.00", "12.5"])
def test_valid_amount_boundaries(app_mod, amount):
    today = date.today().isoformat()
    value, error = app_mod.validate_expense(amount, "Food", today, "")
    assert error is None
    assert value == Decimal(amount)


@pytest.mark.parametrize("amount, message", [
    ("", "Amount is required."),
    ("abc", "Please enter a valid amount."),
    ("1e3", "Please enter a valid amount."),
    ("NaN", "Please enter a valid amount."),
    ("Infinity", "Please enter a valid amount."),
    ("12.345", "Please enter a valid amount."),
    ("0", "Amount must be greater than zero."),
    ("0.00", "Amount must be greater than zero."),
    ("-5", "Amount must be greater than zero."),
    ("1000000.01", "Amount must be ₹10,00,000.00 or less."),
])
def test_amount_errors(app_mod, amount, message):
    today = date.today().isoformat()
    assert app_mod.validate_expense(amount, "Food", today, "") == (None, message)


def test_category_must_be_in_list(app_mod):
    today = date.today().isoformat()
    assert app_mod.validate_expense("5", "", today, "") == (
        None, "Please choose a category from the list.")
    assert app_mod.validate_expense("5", "Gifts", today, "") == (
        None, "Please choose a category from the list.")


@pytest.mark.parametrize("date_value, message", [
    ("", "Date is required."),
    ("05/03/2026", "Please enter a valid date."),
    ("2026-02-30", "Please enter a valid date."),
])
def test_date_errors(app_mod, date_value, message):
    assert app_mod.validate_expense("5", "Food", date_value, "") == (None, message)


def test_future_date_rejected(app_mod):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert app_mod.validate_expense("5", "Food", tomorrow, "") == (
        None, "Date cannot be in the future.")


def test_description_limit(app_mod):
    today = date.today().isoformat()
    assert app_mod.validate_expense("5", "Food", today, "x" * 200)[1] is None
    assert app_mod.validate_expense("5", "Food", today, "x" * 201) == (
        None, "Description must be 200 characters or fewer.")


# ------------------------------------------------------------------ #
# create_expense                                                      #
# ------------------------------------------------------------------ #

def test_create_expense_inserts_one_row(tmp_db, user_a):
    new_id = db.create_expense(user_a, 12.5, "Food", "2026-03-01", "Tea")
    rows = all_expenses()
    assert new_id >= 1
    assert rows == [{"user_id": user_a, "amount": 12.5, "category": "Food",
                     "date": "2026-03-01", "description": "Tea"}]


def test_create_expense_stores_null_description(tmp_db, user_a):
    db.create_expense(user_a, 5, "Other", "2026-03-01", None)
    assert all_expenses()[0]["description"] is None


# ------------------------------------------------------------------ #
# GET /expenses/add                                                   #
# ------------------------------------------------------------------ #

def test_get_form_signed_in(app_mod, client, user_a):
    sign_in(client, user_a)
    resp = client.get("/expenses/add")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    positions = [body.index(f'name="{f}"') for f in ["amount", "category", "date", "description"]]
    assert positions == sorted(positions)
    assert f'max="{date.today().isoformat()}"' in body
    assert f'value="{date.today().isoformat()}"' in body
    assert "Choose a category" in body
    for c in app_mod.CATEGORIES:
        assert f'value="{c}"' in body


def test_get_form_signed_out_redirects(app_mod, client):
    resp = client.get("/expenses/add")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_missing_user_clears_session(app_mod, client):
    sign_in(client, 9999)
    resp = client.get("/expenses/add")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "user_id" not in sess


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_other_methods_not_allowed(app_mod, client, user_a, method):
    sign_in(client, user_a)
    assert client.open("/expenses/add", method=method).status_code == 405


# ------------------------------------------------------------------ #
# POST /expenses/add                                                  #
# ------------------------------------------------------------------ #

def test_post_valid_inserts_and_redirects(app_mod, client, user_a):
    sign_in(client, user_a)
    resp = client.post("/expenses/add", data=valid_form())
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")
    rows = all_expenses()
    assert len(rows) == 1
    assert rows[0]["user_id"] == user_a
    assert rows[0]["amount"] == 250.0
    assert rows[0]["category"] == "Food"
    assert rows[0]["description"] == "Lunch with team"


def test_post_blank_description_stored_as_null(app_mod, client, user_a):
    sign_in(client, user_a)
    client.post("/expenses/add", data=valid_form(description="   "))
    assert all_expenses()[0]["description"] is None


def test_post_ignores_user_id_and_id_fields(app_mod, client, user_a, user_b):
    sign_in(client, user_a)
    client.post("/expenses/add", data=valid_form(user_id=str(user_b), id="9"))
    assert all_expenses()[0]["user_id"] == user_a


@pytest.mark.parametrize("overrides, message", [
    ({"amount": ""}, "Amount is required."),
    ({"amount": "12.345"}, "Please enter a valid amount."),
    ({"amount": "0"}, "Amount must be greater than zero."),
    ({"amount": "1000000.01"}, "Amount must be ₹10,00,000.00 or less."),
    ({"category": "Gifts"}, "Please choose a category from the list."),
    ({"date": ""}, "Date is required."),
    ({"date": "2026-02-30"}, "Please enter a valid date."),
    ({"date": (date.today() + timedelta(days=1)).isoformat()},
     "Date cannot be in the future."),
    ({"description": "x" * 201}, "Description must be 200 characters or fewer."),
])
def test_post_validation_errors(app_mod, client, user_a, overrides, message):
    sign_in(client, user_a)
    resp = client.post("/expenses/add", data=valid_form(**overrides))
    body = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert message in body
    assert all_expenses() == []


def test_post_error_keeps_submitted_values(app_mod, client, user_a):
    sign_in(client, user_a)
    resp = client.post("/expenses/add",
                       data=valid_form(amount="12.345", description="Kept text"))
    body = resp.get_data(as_text=True)
    assert 'value="12.345"' in body
    assert 'value="Kept text"' in body
    assert 'value="Food" selected' in body


def test_post_signed_out_redirects_without_writing(app_mod, client):
    resp = client.post("/expenses/add", data=valid_form())
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    assert all_expenses() == []


def test_markup_and_sql_stored_as_text(app_mod, client, user_a):
    sign_in(client, user_a)
    text = "<b>x</b>'); DROP TABLE expenses; --"
    client.post("/expenses/add", data=valid_form(description=text))
    assert all_expenses()[0]["description"] == text
    body = client.get("/profile").get_data(as_text=True)
    assert "<b>x</b>" not in body
    assert "&lt;b&gt;x&lt;/b&gt;" in body


def test_profile_shows_new_expense_and_link(app_mod, client, user_a):
    sign_in(client, user_a)
    client.post("/expenses/add", data=valid_form(amount="99.50", description="Bus"))
    body = client.get("/profile").get_data(as_text=True)
    assert "Add expense" in body
    assert "₹99.50" in body
    assert "Bus" in body


def test_edit_and_delete_placeholders_unchanged(app_mod, client, user_a):
    sign_in(client, user_a)
    assert client.get("/expenses/1/edit").get_data(as_text=True) == \
        "Edit expense — coming in Step 8"
    assert client.get("/expenses/1/delete").get_data(as_text=True) == \
        "Delete expense — coming in Step 9"
