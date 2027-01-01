from datetime import date, timedelta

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
    return db.create_user(
        "Asha Rao",
        "asha@example.com",
        generate_password_hash("secret123", method="pbkdf2:sha256"),
    )


@pytest.fixture
def user_b(tmp_db):
    return db.create_user(
        "Bala Nair",
        "bala@example.com",
        generate_password_hash("secret123", method="pbkdf2:sha256"),
    )


@pytest.fixture
def expense_a(user_a):
    return db.create_expense(user_a, 12.5, "Food", "2026-03-05", "Lunch")


@pytest.fixture
def expense_b(user_b):
    return db.create_expense(user_b, 99.0, "Shopping", "2026-03-06", "Secret of B")


def sign_in(client, user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = "Test"


def row(expense_id):
    conn = db.get_db()
    try:
        r = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
        return dict(r) if r else None
    finally:
        conn.close()


def count_rows():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    finally:
        conn.close()


def valid_form(**overrides):
    data = {
        "amount": "52.50",
        "category": "Transport",
        "date": "2026-03-04",
        "description": "Bus pass",
    }
    data.update(overrides)
    return data


# ------------------------------------------------------------------ #
# db.get_expense_for_user                                             #
# ------------------------------------------------------------------ #


def test_get_expense_for_owner_returns_row(app_mod, user_a, expense_a):
    found = db.get_expense_for_user(user_a, expense_a)
    assert found["id"] == expense_a
    assert found["amount"] == 12.5
    assert found["category"] == "Food"
    assert found["date"] == "2026-03-05"
    assert found["description"] == "Lunch"


def test_get_expense_for_other_user_returns_none(app_mod, user_b, expense_a):
    assert db.get_expense_for_user(user_b, expense_a) is None


def test_get_expense_unknown_id_returns_none(app_mod, user_a):
    assert db.get_expense_for_user(user_a, 9999) is None


# ------------------------------------------------------------------ #
# db.update_expense                                                   #
# ------------------------------------------------------------------ #


def test_update_expense_changes_one_row(app_mod, user_a, expense_a):
    assert (
        db.update_expense(user_a, expense_a, 20.0, "Bills", "2026-03-01", "Power")
        is True
    )
    assert row(expense_a)["amount"] == 20.0
    assert row(expense_a)["category"] == "Bills"
    assert row(expense_a)["date"] == "2026-03-01"
    assert row(expense_a)["description"] == "Power"


def test_update_expense_wrong_user_changes_nothing(app_mod, user_b, expense_a):
    before = row(expense_a)
    assert (
        db.update_expense(user_b, expense_a, 20.0, "Bills", "2026-03-01", "X") is False
    )
    assert row(expense_a) == before


def test_update_expense_unknown_id_returns_false(app_mod, user_a):
    assert db.update_expense(user_a, 9999, 20.0, "Bills", "2026-03-01", "X") is False


def test_update_expense_none_description_keeps_other_columns(
    app_mod, user_a, expense_a
):
    before = row(expense_a)
    db.update_expense(user_a, expense_a, 30.0, "Health", "2026-03-02", None)
    after = row(expense_a)
    assert after["description"] is None
    assert after["user_id"] == before["user_id"]
    assert after["created_at"] == before["created_at"]


# ------------------------------------------------------------------ #
# GET /expenses/<id>/edit                                             #
# ------------------------------------------------------------------ #


def test_get_form_prefilled_for_owner(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    resp = client.get(f"/expenses/{expense_a}/edit")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Edit expense" in body
    assert f'action="/expenses/{expense_a}/edit"' in body
    assert 'value="12.50"' in body
    assert 'value="Lunch"' in body
    assert 'value="2026-03-05"' in body
    assert 'value="Food" selected' in body
    assert "Choose a category" not in body
    assert f'max="{date.today().isoformat()}"' in body


def test_get_form_field_order(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    body = client.get(f"/expenses/{expense_a}/edit").get_data(as_text=True)
    positions = [
        body.index(f'name="{f}"') for f in ("amount", "category", "date", "description")
    ]
    assert positions == sorted(positions)


def test_get_form_null_description_is_empty(app_mod, client, user_a):
    eid = db.create_expense(user_a, 5.0, "Food", "2026-03-05", None)
    sign_in(client, user_a)
    body = client.get(f"/expenses/{eid}/edit").get_data(as_text=True)
    assert 'maxlength="200" value=""' in body


def test_get_form_escapes_description(app_mod, client, user_a):
    eid = db.create_expense(user_a, 5.0, "Food", "2026-03-05", "<b>x</b>")
    sign_in(client, user_a)
    body = client.get(f"/expenses/{eid}/edit").get_data(as_text=True)
    assert "<b>x</b>" not in body
    assert "&lt;b&gt;x&lt;/b&gt;" in body


def test_get_form_unlisted_category_shows_placeholder(app_mod, client, user_a):
    eid = db.create_expense(user_a, 5.0, "Gifts", "2026-03-05", None)
    sign_in(client, user_a)
    body = client.get(f"/expenses/{eid}/edit").get_data(as_text=True)
    assert '<option value="" disabled selected>Choose a category</option>' in body
    assert 'value="Food" selected' not in body


# ------------------------------------------------------------------ #
# POST /expenses/<id>/edit                                            #
# ------------------------------------------------------------------ #


def test_post_valid_updates_and_redirects(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    created_before = row(expense_a)["created_at"]
    resp = client.post(f"/expenses/{expense_a}/edit", data=valid_form())
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profile")
    after = row(expense_a)
    assert after["amount"] == 52.5
    assert after["category"] == "Transport"
    assert after["date"] == "2026-03-04"
    assert after["description"] == "Bus pass"
    assert after["created_at"] == created_before
    assert count_rows() == 1


def test_post_blank_description_stored_as_null(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    client.post(f"/expenses/{expense_a}/edit", data=valid_form(description="   "))
    assert row(expense_a)["description"] is None


def test_post_boundary_amount_and_description(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    resp = client.post(
        f"/expenses/{expense_a}/edit",
        data=valid_form(amount="1000000", description="x" * 200),
    )
    assert resp.status_code == 302
    assert row(expense_a)["amount"] == 1000000.0
    assert len(row(expense_a)["description"]) == 200


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"amount": ""}, "Amount is required."),
        ({"amount": "abc"}, "Please enter a valid amount."),
        ({"amount": "12.345"}, "Please enter a valid amount."),
        ({"amount": "0"}, "Amount must be greater than zero."),
        ({"amount": "1000000.01"}, "Amount must be ₹10,00,000.00 or less."),
        ({"category": "Gifts"}, "Please choose a category from the list."),
        ({"date": ""}, "Date is required."),
        ({"date": "2026-02-30"}, "Please enter a valid date."),
        (
            {"date": (date.today() + timedelta(days=1)).isoformat()},
            "Date cannot be in the future.",
        ),
        ({"description": "x" * 201}, "Description must be 200 characters or fewer."),
    ],
)
def test_post_validation_errors(app_mod, client, user_a, expense_a, overrides, message):
    sign_in(client, user_a)
    before = row(expense_a)
    resp = client.post(f"/expenses/{expense_a}/edit", data=valid_form(**overrides))
    assert resp.status_code == 400
    assert message in resp.get_data(as_text=True)
    assert row(expense_a) == before


def test_post_error_keeps_submitted_values(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    resp = client.post(
        f"/expenses/{expense_a}/edit",
        data=valid_form(amount="12.345", description="Kept text"),
    )
    body = resp.get_data(as_text=True)
    assert f'action="/expenses/{expense_a}/edit"' in body
    assert 'value="12.345"' in body
    assert 'value="Kept text"' in body
    assert 'value="Transport" selected' in body


def test_post_ignores_user_id_and_id_fields(app_mod, client, user_a, user_b, expense_a):
    sign_in(client, user_a)
    client.post(
        f"/expenses/{expense_a}/edit", data=valid_form(user_id=str(user_b), id="9999")
    )
    assert row(expense_a)["user_id"] == user_a
    assert count_rows() == 1


def test_post_update_failure_returns_404(
    app_mod, client, user_a, expense_a, monkeypatch
):
    monkeypatch.setattr(app_mod, "update_expense", lambda *a, **k: False)
    sign_in(client, user_a)
    assert (
        client.post(f"/expenses/{expense_a}/edit", data=valid_form()).status_code == 404
    )


# ------------------------------------------------------------------ #
# Ownership                                                           #
# ------------------------------------------------------------------ #


def test_other_users_expense_get_is_404(app_mod, client, user_a, expense_b):
    sign_in(client, user_a)
    resp = client.get(f"/expenses/{expense_b}/edit")
    assert resp.status_code == 404
    assert "Secret of B" not in resp.get_data(as_text=True)


def test_other_users_expense_post_is_404_and_unchanged(
    app_mod, client, user_a, expense_b
):
    sign_in(client, user_a)
    before = row(expense_b)
    resp = client.post(f"/expenses/{expense_b}/edit", data=valid_form())
    assert resp.status_code == 404
    assert row(expense_b) == before


def test_unknown_id_is_404(app_mod, client, user_a):
    sign_in(client, user_a)
    assert client.get("/expenses/9999/edit").status_code == 404
    assert client.post("/expenses/9999/edit", data=valid_form()).status_code == 404


def test_non_numeric_id_is_404(app_mod, client, user_a):
    sign_in(client, user_a)
    assert client.get("/expenses/abc/edit").status_code == 404


# ------------------------------------------------------------------ #
# Access                                                              #
# ------------------------------------------------------------------ #


def test_signed_out_get_and_post_redirect_without_writing(app_mod, client, expense_a):
    before = row(expense_a)
    for resp in (
        client.get(f"/expenses/{expense_a}/edit"),
        client.post(f"/expenses/{expense_a}/edit", data=valid_form()),
    ):
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/login")
    assert row(expense_a) == before


def test_missing_user_clears_session(app_mod, client, expense_a):
    sign_in(client, 9999)
    resp = client.get(f"/expenses/{expense_a}/edit")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "user_id" not in sess


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_other_methods_not_allowed(app_mod, client, user_a, expense_a, method):
    sign_in(client, user_a)
    assert client.open(f"/expenses/{expense_a}/edit", method=method).status_code == 405


def test_delete_placeholder_still_returns_text(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    assert (
        client.get(f"/expenses/{expense_a}/delete").get_data(as_text=True)
        == "Delete expense — coming in Step 9"
    )


# ------------------------------------------------------------------ #
# Profile integration                                                 #
# ------------------------------------------------------------------ #


def test_profile_rows_link_to_own_edit_page(app_mod, client, user_a, expense_a):
    other = db.create_expense(user_a, 7.0, "Bills", "2026-03-01", "Water")
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "Actions" in body
    assert f'href="/expenses/{expense_a}/edit"' in body
    assert f'href="/expenses/{other}/edit"' in body
    assert 'aria-label="Edit expense on 05 Mar 2026"' in body


def test_profile_shows_edited_values(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    client.post(
        f"/expenses/{expense_a}/edit",
        data=valid_form(amount="77.25", description="Corrected"),
    )
    body = client.get("/profile").get_data(as_text=True)
    assert "₹77.25" in body
    assert "Corrected" in body
    assert "Lunch" not in body


def test_edit_link_not_in_stat_labels(app_mod, client, user_a, expense_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    cover = body[body.index('class="stats-grid"') : body.index('class="profile-pages"')]
    assert "Edit" not in cover
