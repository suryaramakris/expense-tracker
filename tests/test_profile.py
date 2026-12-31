import sqlite3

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


def add_expense(user_id, amount, category, date, description="x"):
    conn = db.get_db()
    conn.execute(
        "INSERT INTO expenses (user_id, amount, category, date, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, amount, category, date, description),
    )
    conn.commit()
    conn.close()


def sign_in(client, user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = "Test"


# ------------------------------------------------------------------ #
# Pure helpers                                                        #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("amount, expected", [
    (0, "₹0.00"),
    (12.5, "₹12.50"),
    (1234.5, "₹1,234.50"),
    (100000, "₹1,00,000.00"),
    (1234567.891, "₹12,34,567.89"),
    (2.675, "₹2.68"),
    (12.345, "₹12.35"),
])
def test_format_currency(app_mod, amount, expected):
    assert app_mod.format_currency(amount) == expected


def test_format_date(app_mod):
    assert app_mod.format_date("2026-03-05") == "05 Mar 2026"
    assert app_mod.format_date("not-a-date") == "not-a-date"


def test_format_member_since(app_mod):
    assert app_mod.format_member_since("2026-12-29 17:39:00") == "December 2026"
    assert app_mod.format_member_since(None) == "—"
    assert app_mod.format_member_since("bogus") == "—"


def test_summarize_empty(app_mod):
    s = app_mod.summarize_categories([])
    assert s == {
        "total": 0,
        "total_display": "₹0.00",
        "count": 0,
        "top_category": None,
        "top_display": "—",
        "categories": [],
    }


def test_summarize_single_category(app_mod):
    s = app_mod.summarize_categories([{"category": "Food", "total": 50.0, "count": 2}])
    assert s["total"] == 50.0
    assert s["count"] == 2
    assert s["top_category"] == "Food"
    assert s["categories"][0]["share"] == 100.0


def test_summarize_sorts_and_shares(app_mod):
    rows = [
        {"category": "Food", "total": 30.0, "count": 1},
        {"category": "Bills", "total": 70.0, "count": 1},
    ]
    s = app_mod.summarize_categories(rows)
    assert [c["category"] for c in s["categories"]] == ["Bills", "Food"]
    assert [c["share"] for c in s["categories"]] == [70.0, 30.0]
    assert s["top_category"] == "Bills"


def test_summarize_tie_goes_to_alphabetical_first(app_mod):
    rows = [
        {"category": "Food", "total": 40.0, "count": 1},
        {"category": "Bills", "total": 40.0, "count": 1},
    ]
    s = app_mod.summarize_categories(rows)
    assert s["top_category"] == "Bills"
    assert [c["category"] for c in s["categories"]] == ["Bills", "Food"]


def test_summarize_zero_total_has_no_division_error(app_mod):
    rows = [{"category": "Food", "total": 0.0, "count": 1}]
    s = app_mod.summarize_categories(rows)
    assert s["categories"][0]["share"] == 0.0


@pytest.mark.parametrize("small, large, expected", [
    (1, 799, 0.1),   # 0.125%
    (1, 399, 0.3),   # exactly 0.25%; round() would give 0.2
])
def test_share_rounds_half_up(app_mod, small, large, expected):
    rows = [
        {"category": "Bills", "total": large, "count": 1},
        {"category": "Food", "total": small, "count": 1},
    ]
    assert app_mod.summarize_categories(rows)["categories"][1]["share"] == expected


def test_summarize_offsets_are_running_totals(app_mod):
    rows = [
        {"category": "Bills", "total": 50.0, "count": 1},
        {"category": "Food", "total": 30.1, "count": 1},
        {"category": "Other", "total": 20.2, "count": 1},
    ]
    s = app_mod.summarize_categories(rows)
    assert [c["offset"] for c in s["categories"]] == [0, 50.0, 80.1]


def test_unknown_category_uses_other_class(app_mod):
    rows = [
        {"category": 'x" onload="y', "total": 2.0, "count": 1},
        {"category": "Food", "total": 1.0, "count": 1},
    ]
    s = app_mod.summarize_categories(rows)
    assert [c["css_class"] for c in s["categories"]] == ["cat-other", "cat-food"]


# ------------------------------------------------------------------ #
# Database helpers                                                    #
# ------------------------------------------------------------------ #

def test_get_user_by_id_omits_password_hash(user_a):
    row = db.get_user_by_id(user_a)
    assert row["name"] == "Asha Rao"
    assert row["email"] == "asha@example.com"
    assert "password_hash" not in row.keys()


def test_get_user_by_id_missing_returns_none(tmp_db):
    assert db.get_user_by_id(999) is None


def test_get_category_totals_only_this_user_and_sorted(user_a, user_b):
    add_expense(user_a, 10, "Food", "2026-01-01")
    add_expense(user_a, 50, "Bills", "2026-01-02")
    add_expense(user_a, 25, "Bills", "2026-01-03")
    add_expense(user_b, 999, "Food", "2026-01-01")

    rows = db.get_category_totals(user_a)
    assert [r["category"] for r in rows] == ["Bills", "Food"]
    assert rows[0]["total"] == 75.0
    assert rows[0]["count"] == 2
    assert rows[1]["total"] == 10.0


def test_get_category_totals_empty(user_a):
    assert db.get_category_totals(user_a) == []


def test_get_recent_expenses_limit_and_order(user_a):
    for day in range(1, 13):
        add_expense(user_a, day, "Food", f"2026-01-{day:02d}")
    rows = db.get_recent_expenses(user_a, limit=10)
    assert len(rows) == 10
    assert rows[0]["date"] == "2026-01-12"
    assert rows[-1]["date"] == "2026-01-03"


def test_get_recent_expenses_same_date_higher_id_first(user_a):
    add_expense(user_a, 1, "Food", "2026-02-01", "first")
    add_expense(user_a, 2, "Food", "2026-02-01", "second")
    rows = db.get_recent_expenses(user_a, limit=10)
    assert [r["description"] for r in rows] == ["second", "first"]


def test_get_recent_expenses_only_requested_user(user_a, user_b):
    add_expense(user_a, 1, "Food", "2026-02-01", "mine")
    add_expense(user_b, 1, "Food", "2026-02-01", "theirs")
    rows = db.get_recent_expenses(user_a, limit=10)
    assert [r["description"] for r in rows] == ["mine"]


def test_init_db_twice_creates_index(tmp_db):
    db.init_db()
    db.init_db()
    conn = sqlite3.connect(str(tmp_db))
    names = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index'")]
    conn.close()
    assert "idx_expenses_user_date" in names


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

def test_signed_out_redirects_to_login(client):
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_post_not_allowed(client, user_a):
    sign_in(client, user_a)
    assert client.post("/profile").status_code == 405


def test_signed_in_renders_name_and_email(client, user_a):
    sign_in(client, user_a)
    resp = client.get("/profile")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Asha Rao" in body
    assert "asha@example.com" in body
    assert "Member since" in body


def test_totals_and_top_category(client, user_a):
    add_expense(user_a, 120.00, "Bills", "2026-01-05")
    add_expense(user_a, 12.50, "Food", "2026-01-01")
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "₹132.50" in body
    assert ">2<" in body
    assert "Bills" in body


def test_demo_seed_totals(client, tmp_db):
    db.seed_db()
    demo = db.get_user_by_email("demo@spendly.com")
    sign_in(client, demo["id"])
    body = client.get("/profile").get_data(as_text=True)
    assert "₹316.45" in body
    assert ">8<" in body
    assert "Bills" in body


def test_empty_account_shows_empty_states(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "₹0.00" in body
    assert body.count("No expenses yet.") == 2
    assert "<th" not in body
    assert "spend-bar" not in body


def test_bar_has_one_segment_per_category(client, user_a):
    add_expense(user_a, 75, "Bills", "2026-01-01")
    add_expense(user_a, 20, "Food", "2026-01-02")
    add_expense(user_a, 5, "Food", "2026-01-03")
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert body.count("<rect") == 2
    assert 'viewBox="0 0 100.0 1"' in body
    assert "75.0%" in body
    assert "25.0%" in body


def test_avatar_shows_uppercase_initial(client, tmp_db):
    uid = db.create_user("asha", "lower@example.com", "unused")
    sign_in(client, uid)
    body = client.get("/profile").get_data(as_text=True)
    assert 'class="profile-avatar" aria-hidden="true">A</div>' in body


def test_password_hash_not_in_page(client, user_a):
    stored = db.get_user_by_email("asha@example.com")["password_hash"]
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert stored not in body
    assert "pbkdf2" not in body


def test_recent_table_capped_at_ten(client, user_a):
    for day in range(1, 12):
        add_expense(user_a, 1, "Food", f"2026-01-{day:02d}", f"item-{day:02d}")
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "item-11" in body
    assert "item-02" in body
    assert "item-01" not in body


def test_other_users_expenses_not_shown(client, user_a, user_b):
    add_expense(user_b, 777, "Shopping", "2026-01-01", "secret-of-b")
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "secret-of-b" not in body
    assert "₹777.00" not in body


def test_missing_user_clears_session_and_redirects(client, tmp_db):
    sign_in(client, 999)
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_login_page_with_stale_session_does_not_loop(client, tmp_db):
    sign_in(client, 999)
    resp = client.get("/login", follow_redirects=True)
    assert resp.status_code == 200
    assert "Welcome back" in resp.get_data(as_text=True)


def test_query_string_user_id_ignored(client, user_a, user_b):
    sign_in(client, user_a)
    body = client.get(f"/profile?user_id={user_b}").get_data(as_text=True)
    assert "Asha Rao" in body
    assert "Bala Nair" not in body


def test_name_is_escaped(client, tmp_db):
    uid = db.create_user("<script>x</script>", "esc@example.com",
                         generate_password_hash("secret123", method="pbkdf2:sha256"))
    sign_in(client, uid)
    body = client.get("/profile").get_data(as_text=True)
    assert "&lt;script&gt;x&lt;/script&gt;" in body
    assert "<script>x</script>" not in body


def test_null_description_shows_dash(client, user_a):
    add_expense(user_a, 5, "Food", "2026-01-01", None)
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "<td>—</td>" in body


# ------------------------------------------------------------------ #
# Navbar profile icon                                                 #
# ------------------------------------------------------------------ #

def test_navbar_icon_shown_when_signed_in(client, user_a):
    sign_in(client, user_a)
    body = client.get("/").get_data(as_text=True)
    assert 'href="/profile"' in body
    assert 'class="nav-profile"' in body
    assert "Log out" in body


def test_navbar_shows_user_name_under_profile_icon(client, user_a):
    sign_in(client, user_a)
    body = client.get("/").get_data(as_text=True)
    # sign_in helper sets user_name to "Test"
    assert 'class="nav-user-name">Test</span>' in body
    assert body.index('class="nav-profile"') < body.index('class="nav-user-name"')


def test_navbar_hides_user_name_when_signed_out(client):
    body = client.get("/").get_data(as_text=True)
    assert "nav-user-name" not in body


def test_navbar_icon_hidden_when_signed_out(client):
    body = client.get("/").get_data(as_text=True)
    assert 'class="nav-profile"' not in body
    assert "Sign in" in body
    assert "Get started" in body
