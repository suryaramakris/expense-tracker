from datetime import date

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


TODAY = date(2026, 12, 31)


# ------------------------------------------------------------------ #
# parse_iso_date                                                      #
# ------------------------------------------------------------------ #

def test_parse_iso_date_valid(app_mod):
    assert app_mod.parse_iso_date("2026-03-05") == date(2026, 3, 5)


@pytest.mark.parametrize("value", [
    "", "2026-3-5", "20260305", "2026-02-30", "0000-01-01", "abc", "05/03/2026",
])
def test_parse_iso_date_rejects_bad_input(app_mod, value):
    assert app_mod.parse_iso_date(value) is None


# ------------------------------------------------------------------ #
# month_range                                                         #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("today, months, first, last", [
    (date(2026, 12, 31), 1, "2026-12-01", "2026-12-31"),
    (date(2026, 12, 31), 3, "2026-10-01", "2026-12-31"),
    (date(2026, 1, 15), 3, "2025-11-01", "2026-01-31"),
    (date(2026, 2, 10), 3, "2025-12-01", "2026-02-28"),
    (date(2028, 2, 10), 1, "2028-02-01", "2028-02-29"),
])
def test_month_range(app_mod, today, months, first, last):
    start, end = app_mod.month_range(today, months)
    assert start.isoformat() == first
    assert end.isoformat() == last


# ------------------------------------------------------------------ #
# resolve_period                                                      #
# ------------------------------------------------------------------ #

def test_resolve_missing_range_is_all_time(app_mod):
    p = app_mod.resolve_period({}, TODAY)
    assert p["key"] == "all"
    assert p["start"] is None and p["end"] is None
    assert p["label"] == "All time"
    assert p["error"] is None
    assert p["custom_open"] is False


@pytest.mark.parametrize("args", [{"range": ""}, {"range": "bogus"}, {"range": "ALL"}])
def test_resolve_unknown_range_is_all_time(app_mod, args):
    p = app_mod.resolve_period(args, TODAY)
    assert p["key"] == "all"
    assert p["error"] is None


def test_resolve_this_month(app_mod):
    p = app_mod.resolve_period({"range": "this-month"}, TODAY)
    assert (p["key"], p["start"], p["end"]) == ("this-month", "2026-12-01", "2026-12-31")
    assert p["label"] == "01 Dec 2026 – 31 Dec 2026"


def test_resolve_last_3_months(app_mod):
    p = app_mod.resolve_period({"range": "last-3-months"}, TODAY)
    assert (p["start"], p["end"]) == ("2026-10-01", "2026-12-31")


def test_resolve_custom_valid(app_mod):
    p = app_mod.resolve_period(
        {"range": "custom", "from": " 2026-03-01 ", "to": "2026-03-31"}, TODAY)
    assert (p["key"], p["start"], p["end"]) == ("custom", "2026-03-01", "2026-03-31")
    assert p["custom_open"] is True
    assert p["from_value"] == "2026-03-01"
    assert p["to_value"] == "2026-03-31"
    assert p["error"] is None


def test_resolve_single_day_label_shows_one_date(app_mod):
    p = app_mod.resolve_period(
        {"range": "custom", "from": "2026-03-05", "to": "2026-03-05"}, TODAY)
    assert p["label"] == "05 Mar 2026"


@pytest.mark.parametrize("args, message", [
    ({"range": "custom"}, "Please choose both a start and an end date."),
    ({"range": "custom", "from": "2026-03-01", "to": "  "},
     "Please choose both a start and an end date."),
    ({"range": "custom", "from": "05/03/2026", "to": "2026-03-31"},
     "Please enter valid dates."),
    ({"range": "custom", "from": "2026-02-30", "to": "2026-03-31"},
     "Please enter valid dates."),
    ({"range": "custom", "from": "2026-03-31", "to": "2026-03-01"},
     "Start date must be on or before the end date."),
])
def test_resolve_custom_errors(app_mod, args, message):
    p = app_mod.resolve_period(args, TODAY)
    assert p["error"] == message
    assert p["key"] == "all"
    assert p["start"] is None and p["end"] is None
    assert p["label"] == "All time"
    assert p["custom_open"] is True


def test_resolve_dates_ignored_without_custom(app_mod):
    p = app_mod.resolve_period({"from": "2026-01-01", "to": "2026-01-31"}, TODAY)
    assert p["key"] == "all"
    assert p["start"] is None
    assert p["custom_open"] is False


# ------------------------------------------------------------------ #
# Database helpers with date limits                                   #
# ------------------------------------------------------------------ #

def test_totals_without_dates_include_everything(user_a):
    add_expense(user_a, 10, "Food", "2026-01-01")
    add_expense(user_a, 20, "Food", "2026-06-01")
    rows = db.get_category_totals(user_a)
    assert rows[0]["total"] == 30.0


def test_totals_inclusive_boundaries_and_excluded_days(user_a):
    add_expense(user_a, 1, "Food", "2026-02-28")
    add_expense(user_a, 2, "Food", "2026-03-01")
    add_expense(user_a, 4, "Food", "2026-03-31")
    add_expense(user_a, 8, "Food", "2026-04-01")
    rows = db.get_category_totals(user_a, start="2026-03-01", end="2026-03-31")
    assert rows[0]["total"] == 6.0
    assert rows[0]["count"] == 2


def test_totals_start_only_and_end_only(user_a):
    add_expense(user_a, 1, "Food", "2026-02-28")
    add_expense(user_a, 2, "Food", "2026-03-01")
    assert db.get_category_totals(user_a, start="2026-03-01")[0]["total"] == 2.0
    assert db.get_category_totals(user_a, end="2026-02-28")[0]["total"] == 1.0


def test_totals_only_this_user_within_range(user_a, user_b):
    add_expense(user_a, 10, "Food", "2026-03-10")
    add_expense(user_b, 999, "Food", "2026-03-10")
    rows = db.get_category_totals(user_a, start="2026-03-01", end="2026-03-31")
    assert rows[0]["total"] == 10.0


def test_recent_limit_applied_after_filter(user_a):
    for day in range(1, 13):
        add_expense(user_a, 1, "Food", f"2026-03-{day:02d}")
    add_expense(user_a, 1, "Food", "2026-04-01")
    rows = db.get_recent_expenses(user_a, limit=10, start="2026-03-01", end="2026-03-31")
    assert len(rows) == 10
    assert rows[0]["date"] == "2026-03-12"
    assert rows[-1]["date"] == "2026-03-03"


def test_recent_inclusive_boundaries(user_a):
    add_expense(user_a, 1, "Food", "2026-02-28", "before")
    add_expense(user_a, 1, "Food", "2026-03-01", "first-day")
    add_expense(user_a, 1, "Food", "2026-03-31", "last-day")
    add_expense(user_a, 1, "Food", "2026-04-01", "after")
    rows = db.get_recent_expenses(user_a, limit=10, start="2026-03-01", end="2026-03-31")
    assert [r["description"] for r in rows] == ["last-day", "first-day"]


def test_recent_malformed_date_kept_without_range(user_a):
    add_expense(user_a, 1, "Food", "not-a-date", "odd")
    rows = db.get_recent_expenses(user_a, limit=10)
    assert [r["description"] for r in rows] == ["odd"]


def test_recent_only_this_user_within_range(user_a, user_b):
    add_expense(user_a, 1, "Food", "2026-03-10", "mine")
    add_expense(user_b, 1, "Food", "2026-03-10", "theirs")
    rows = db.get_recent_expenses(user_a, limit=10, start="2026-03-01", end="2026-03-31")
    assert [r["description"] for r in rows] == ["mine"]


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

def test_custom_range_totals_and_period_line(client, user_a):
    add_expense(user_a, 75, "Bills", "2026-03-01")
    add_expense(user_a, 25, "Food", "2026-03-31")
    add_expense(user_a, 500, "Food", "2026-04-01")
    sign_in(client, user_a)
    resp = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "₹100.00" in body
    assert "Period: 01 Mar 2026 – 31 Mar 2026" in body
    assert "75.0%" in body and "25.0%" in body


def test_custom_range_marks_custom_active_and_refills_inputs(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert 'class="profile-filter-custom is-active"' in body
    assert 'aria-current="true"' not in body
    assert 'value="2026-03-01"' in body
    assert 'value="2026-03-31"' in body


def test_preset_this_month_counts_only_today(client, user_a):
    today = date.today().isoformat()
    add_expense(user_a, 40, "Food", today)
    add_expense(user_a, 999, "Food", "2000-01-01")
    sign_in(client, user_a)
    resp = client.get("/profile?range=this-month")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "₹40.00" in body
    assert "₹999.00" not in body
    assert body.count('aria-current="true"') == 1
    active = body[body.index('aria-current="true"') - 200:body.index('aria-current="true"')]
    assert 'range=this-month' in active


def test_all_time_shows_everything(client, user_a):
    add_expense(user_a, 40, "Food", date.today().isoformat())
    add_expense(user_a, 999, "Food", "2000-01-01")
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "₹1,039.00" in body
    assert "Period: All time" in body


def test_empty_period_text_differs_from_empty_account(client, user_a):
    add_expense(user_a, 5, "Food", "2026-01-01")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-06-01&to=2026-06-30").get_data(as_text=True)
    assert body.count("No expenses in this period.") == 2
    assert "No expenses yet." not in body
    assert "₹0.00" in body


def test_empty_account_all_time_keeps_original_text(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert body.count("No expenses yet.") == 2
    assert "No expenses in this period." not in body


@pytest.mark.parametrize("query, message", [
    ("range=custom", "Please choose both a start and an end date."),
    ("range=custom&from=05/03/2026&to=2026-03-31", "Please enter valid dates."),
    ("range=custom&from=2026-02-30&to=2026-03-31", "Please enter valid dates."),
    ("range=custom&from=2026-03-31&to=2026-03-01",
     "Start date must be on or before the end date."),
])
def test_invalid_range_returns_400_with_all_time(client, user_a, query, message):
    add_expense(user_a, 5, "Food", "2026-01-01")
    sign_in(client, user_a)
    resp = client.get(f"/profile?{query}")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert message in body
    assert "Period: All time" in body
    assert "₹5.00" in body
    assert 'class="auth-error"' in body


def test_invalid_range_keeps_submitted_values(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-31&to=2026-03-01").get_data(as_text=True)
    assert 'value="2026-03-31"' in body
    assert 'value="2026-03-01"' in body


def test_unknown_range_is_200_all_time(client, user_a):
    sign_in(client, user_a)
    resp = client.get("/profile?range=bogus")
    assert resp.status_code == 200
    assert "Period: All time" in resp.get_data(as_text=True)


def test_dates_without_custom_are_ignored(client, user_a):
    add_expense(user_a, 5, "Food", "2026-01-01")
    sign_in(client, user_a)
    resp = client.get("/profile?from=2026-06-01&to=2026-06-30")
    assert resp.status_code == 200
    assert "₹5.00" in resp.get_data(as_text=True)


def test_injection_strings_rejected_and_escaped(client, user_a):
    sign_in(client, user_a)
    payload = '"><script>x</script>'
    resp = client.get("/profile", query_string={"range": "custom", "from": payload, "to": "x"})
    body = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert "Please enter valid dates." in body
    assert "<script>x</script>" not in body
    assert "&#34;&gt;&lt;script&gt;" in body or "&quot;&gt;&lt;script&gt;" in body


def test_sql_injection_string_rejected(client, user_a):
    sign_in(client, user_a)
    resp = client.get("/profile", query_string={
        "range": "custom", "from": "' OR 1=1 --", "to": "2026-03-31"})
    assert resp.status_code == 400


def test_other_users_expenses_hidden_under_filter(client, user_a, user_b):
    add_expense(user_b, 777, "Shopping", "2026-03-10", "secret-of-b")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert "secret-of-b" not in body
    assert "₹777.00" not in body


def test_user_id_query_parameter_ignored_with_filter(client, user_a, user_b):
    sign_in(client, user_a)
    body = client.get(f"/profile?range=all&user_id={user_b}").get_data(as_text=True)
    assert "Asha Rao" in body
    assert "Bala Nair" not in body


def test_signed_out_with_filter_redirects_to_login(client, tmp_db):
    resp = client.get("/profile?range=this-month")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_post_still_not_allowed(client, user_a):
    sign_in(client, user_a)
    assert client.post("/profile?range=this-month").status_code == 405


def test_missing_user_with_filter_clears_session(client, tmp_db):
    sign_in(client, 999)
    resp = client.get("/profile?range=this-month")
    assert resp.status_code == 302
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_filter_links_and_form_present(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert 'href="/profile?range=this-month"' in body
    assert 'href="/profile?range=last-3-months"' in body
    assert 'method="get"' in body
    assert 'name="from"' in body and 'name="to"' in body
    assert "<details" in body
    assert "<form" in body and "method=\"post\"" not in body.lower()


# ------------------------------------------------------------------ #
# Additional coverage: resolve_period                                 #
# ------------------------------------------------------------------ #

def test_resolve_last_3_months_label_and_key(app_mod):
    p = app_mod.resolve_period({"range": "last-3-months"}, TODAY)
    assert p["key"] == "last-3-months"
    assert p["label"] == "01 Oct 2026 – 31 Dec 2026"
    assert p["custom_open"] is False
    assert p["from_value"] == "" and p["to_value"] == ""


def test_resolve_last_3_months_year_boundary(app_mod):
    p = app_mod.resolve_period({"range": "last-3-months"}, date(2026, 1, 15))
    assert (p["start"], p["end"]) == ("2025-11-01", "2026-01-31")


def test_resolve_this_month_leap_february(app_mod):
    p = app_mod.resolve_period({"range": "this-month"}, date(2028, 2, 10))
    assert (p["start"], p["end"]) == ("2028-02-01", "2028-02-29")


@pytest.mark.parametrize("range_key", ["this-month", "last-3-months"])
def test_resolve_presets_ignore_from_and_to(app_mod, range_key):
    p = app_mod.resolve_period(
        {"range": range_key, "from": "garbage", "to": "2000-01-01"}, TODAY)
    assert p["error"] is None
    assert p["from_value"] == "" and p["to_value"] == ""
    assert p["end"] == "2026-12-31"


@pytest.mark.parametrize("args", [
    {"range": "custom", "from": "", "to": "2026-03-31"},
    {"range": "custom", "from": "   ", "to": "2026-03-31"},
    {"range": "custom", "from": "2026-03-01"},
])
def test_resolve_custom_blank_or_missing_end_is_rule_1(app_mod, args):
    assert app_mod.resolve_period(args, TODAY)["error"] == \
        "Please choose both a start and an end date."


@pytest.mark.parametrize("value", ["2026-3-5", "20260305", "abc", "0000-01-01"])
@pytest.mark.parametrize("side", ["from", "to"])
def test_resolve_custom_invalid_format_either_side(app_mod, value, side):
    args = {"range": "custom", "from": "2026-03-01", "to": "2026-03-31"}
    args[side] = value
    assert app_mod.resolve_period(args, TODAY)["error"] == "Please enter valid dates."


def test_resolve_rule_2_reported_before_rule_3(app_mod):
    p = app_mod.resolve_period(
        {"range": "custom", "from": "2026-03-31", "to": "2026-02-30"}, TODAY)
    assert p["error"] == "Please enter valid dates."


def test_resolve_rule_1_reported_before_rule_2(app_mod):
    p = app_mod.resolve_period({"range": "custom", "from": "abc", "to": ""}, TODAY)
    assert p["error"] == "Please choose both a start and an end date."


def test_resolve_error_keeps_submitted_values(app_mod):
    p = app_mod.resolve_period(
        {"range": "custom", "from": "2026-03-31", "to": "2026-03-01"}, TODAY)
    assert p["from_value"] == "2026-03-31"
    assert p["to_value"] == "2026-03-01"


def test_resolve_error_message_has_no_user_input(app_mod):
    p = app_mod.resolve_period(
        {"range": "custom", "from": "<script>", "to": "x"}, TODAY)
    assert "<script>" not in p["error"]


# ------------------------------------------------------------------ #
# Additional coverage: database helpers                               #
# ------------------------------------------------------------------ #

def test_recent_same_date_ordered_by_id_desc(user_a):
    add_expense(user_a, 1, "Food", "2026-03-10", "first")
    add_expense(user_a, 1, "Food", "2026-03-10", "second")
    add_expense(user_a, 1, "Food", "2026-03-10", "third")
    rows = db.get_recent_expenses(user_a, limit=10, start="2026-03-10", end="2026-03-10")
    assert [r["description"] for r in rows] == ["third", "second", "first"]


def test_recent_start_only_and_end_only(user_a):
    add_expense(user_a, 1, "Food", "2026-02-28", "feb")
    add_expense(user_a, 1, "Food", "2026-03-01", "mar")
    assert [r["description"] for r in
            db.get_recent_expenses(user_a, limit=10, start="2026-03-01")] == ["mar"]
    assert [r["description"] for r in
            db.get_recent_expenses(user_a, limit=10, end="2026-02-28")] == ["feb"]


def test_totals_malformed_date_kept_without_range(user_a):
    add_expense(user_a, 7, "Food", "not-a-date")
    rows = db.get_category_totals(user_a)
    assert rows[0]["total"] == 7.0


def test_malformed_date_follows_text_comparison_in_range(user_a):
    # "abc" sorts after "2026-..." so it is above any numeric end date
    add_expense(user_a, 1, "Food", "abc", "odd")
    assert db.get_recent_expenses(user_a, limit=10, start="2026-01-01", end="2026-12-31") == []
    assert len(db.get_recent_expenses(user_a, limit=10, start="2026-01-01")) == 1


def test_totals_empty_range_returns_no_rows(user_a):
    add_expense(user_a, 1, "Food", "2026-01-01")
    assert list(db.get_category_totals(user_a, start="2026-06-01", end="2026-06-30")) == []


# ------------------------------------------------------------------ #
# Additional coverage: filter controls                                #
# ------------------------------------------------------------------ #

def test_filter_is_first_element_in_profile_pages(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    after = body.split('<div class="profile-pages">', 1)[1].lstrip()
    assert after.startswith('<div class="profile-filter"')


def test_filter_option_order(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    positions = [body.index(t) for t in
                 (">All time</a>", ">This month</a>", ">Last 3 months</a>", ">Custom range</summary>")]
    assert positions == sorted(positions)


def test_all_time_link_has_no_query_string(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert 'href="/profile"' in body


def test_default_view_marks_only_all_time_active(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert body.count('aria-current="true"') == 1
    i = body.index('aria-current="true"')
    assert body[i:i + 80].count("All time") == 1
    assert "is-active" not in body


def test_last_3_months_marks_only_that_preset_active(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=last-3-months").get_data(as_text=True)
    assert body.count('aria-current="true"') == 1
    i = body.index('aria-current="true"')
    assert "Last 3 months</a>" in body[i:i + 80]
    assert "is-active" not in body


def test_details_closed_by_default_and_for_presets(client, user_a):
    sign_in(client, user_a)
    for url in ("/profile", "/profile?range=this-month", "/profile?range=bogus"):
        body = client.get(url).get_data(as_text=True)
        tag = body[body.index("<details"):]
        tag = tag[:tag.index(">")]
        assert "open" not in tag.split()


def test_details_open_for_valid_custom_range(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    tag = body[body.index("<details"):]
    tag = tag[:tag.index(">")]
    assert "open" in tag.split()


def test_details_open_on_error(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom").get_data(as_text=True)
    tag = body[body.index("<details"):]
    tag = tag[:tag.index(">")]
    assert "open" in tag.split()


@pytest.mark.parametrize("url", [
    "/profile", "/profile?range=this-month", "/profile?range=last-3-months",
])
def test_inputs_empty_for_non_custom_ranges(client, user_a, url):
    sign_in(client, user_a)
    body = client.get(url).get_data(as_text=True)
    assert 'name="from"' in body
    assert 'value=""' in body
    assert body.count('value=""') == 2


def test_inputs_empty_when_dates_given_without_custom(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?from=2026-01-01&to=2026-01-31").get_data(as_text=True)
    assert 'value="2026-01-01"' not in body
    assert body.count('value=""') == 2


def test_form_labels_and_apply_button(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert ">From</label>" in body
    assert ">To</label>" in body
    assert ">Apply</button>" in body


def test_error_view_marks_all_time_active_and_no_custom_active(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-31&to=2026-03-01").get_data(as_text=True)
    assert body.count('aria-current="true"') == 1
    i = body.index('aria-current="true"')
    assert "All time</a>" in body[i:i + 80]
    assert "is-active" not in body


def test_error_message_shown_once_above_form(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-31&to=2026-03-01").get_data(as_text=True)
    msg = "Start date must be on or before the end date."
    assert body.count(msg) == 1
    assert body.index(msg) < body.index("<form")


def test_no_error_element_on_valid_requests(client, user_a):
    sign_in(client, user_a)
    for url in ("/profile", "/profile?range=custom&from=2026-03-01&to=2026-03-31"):
        assert 'class="auth-error"' not in client.get(url).get_data(as_text=True)


# ------------------------------------------------------------------ #
# Additional coverage: period line                                    #
# ------------------------------------------------------------------ #

def test_period_line_between_header_and_stats(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert body.index("</header>") < body.index("Period:") < body.index('class="stats-grid"')


def test_period_line_single_day_shows_one_date(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-05&to=2026-03-05").get_data(as_text=True)
    assert "Period: 05 Mar 2026</p>" in body


def test_period_line_for_presets_uses_en_dash_dates(client, user_a):
    sign_in(client, user_a)
    for url in ("/profile?range=this-month", "/profile?range=last-3-months"):
        body = client.get(url).get_data(as_text=True)
        line = body[body.index("Period:"):]
        line = line[:line.index("</p>")]
        assert " – " in line


def test_period_line_has_no_stat_labels(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    line = body[body.index("Period:"):]
    line = line[:line.index("</p>")]
    for word in ("Total spent", "Expenses", "Top category"):
        assert word not in line


# ------------------------------------------------------------------ #
# Additional coverage: figures under a period                         #
# ------------------------------------------------------------------ #

def test_last_3_months_route_counts_today_excludes_old(client, user_a):
    add_expense(user_a, 30, "Food", date.today().isoformat())
    add_expense(user_a, 999, "Food", "2000-01-01")
    sign_in(client, user_a)
    resp = client.get("/profile?range=last-3-months")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "₹30.00" in body and "₹999.00" not in body


def test_custom_single_day_counts_only_that_day(client, user_a):
    add_expense(user_a, 11, "Food", "2026-03-04")
    add_expense(user_a, 22, "Food", "2026-03-05")
    add_expense(user_a, 44, "Food", "2026-03-06")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-05&to=2026-03-05").get_data(as_text=True)
    assert "₹22.00" in body
    assert "₹11.00" not in body and "₹44.00" not in body


def test_custom_range_excludes_days_either_side(client, user_a):
    add_expense(user_a, 111, "Food", "2026-02-28")
    add_expense(user_a, 222, "Food", "2026-04-01")
    add_expense(user_a, 5, "Food", "2026-03-15")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert "₹5.00" in body
    assert "₹111.00" not in body and "₹222.00" not in body


def test_top_category_and_count_reflect_period(client, user_a):
    add_expense(user_a, 900, "Shopping", "2026-01-10")
    add_expense(user_a, 10, "Food", "2026-03-10")
    add_expense(user_a, 20, "Food", "2026-03-11")
    add_expense(user_a, 5, "Bills", "2026-03-12")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert "Shopping" not in body
    assert ">3</span>" in body
    top = body[body.index("Top category"):]
    assert "Food" in top[:120]


def test_shares_use_period_total_not_all_time(client, user_a):
    add_expense(user_a, 9000, "Shopping", "2026-01-10")
    add_expense(user_a, 50, "Food", "2026-03-10")
    add_expense(user_a, 50, "Bills", "2026-03-11")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert body.count("50.0%") == 2


def test_more_than_10_in_period_count_all_recent_shows_10(client, user_a):
    for day in range(1, 13):
        add_expense(user_a, 1, "Food", f"2026-03-{day:02d}", f"row{day:02d}")
    add_expense(user_a, 1, "Food", "2026-04-01", "outside")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert ">12</span>" in body
    assert body.count('class="recent-date"') == 10
    assert "row12" in body and "row03" in body
    assert "row02" not in body and "row01" not in body
    assert "outside" not in body


def test_recent_table_dates_newest_first_in_period(client, user_a):
    add_expense(user_a, 1, "Food", "2026-03-01", "older")
    add_expense(user_a, 1, "Food", "2026-03-20", "newer")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert body.index("newer") < body.index("older")


def test_empty_period_stats_zero_and_dash(client, user_a):
    add_expense(user_a, 5, "Food", "2026-01-01")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-06-01&to=2026-06-30").get_data(as_text=True)
    assert "₹0.00" in body
    assert ">0</span>" in body
    assert ">—</span>" in body
    assert "<th" not in body


def test_empty_period_via_preset_uses_period_text(client, user_a):
    add_expense(user_a, 5, "Food", "2000-01-01")
    sign_in(client, user_a)
    body = client.get("/profile?range=this-month").get_data(as_text=True)
    assert body.count("No expenses in this period.") == 2
    assert 'class="profile-filter"' in body


def test_empty_period_keeps_filter_available(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-06-01&to=2026-06-30").get_data(as_text=True)
    assert 'href="/profile?range=this-month"' in body
    assert 'name="from"' in body


def test_all_time_includes_malformed_stored_date(client, user_a):
    add_expense(user_a, 13, "Food", "not-a-date", "odd-row")
    sign_in(client, user_a)
    body = client.get("/profile").get_data(as_text=True)
    assert "₹13.00" in body
    assert "not-a-date" in body


def test_malformed_stored_date_excluded_from_numeric_range(client, user_a):
    add_expense(user_a, 13, "Food", "abc", "odd-row")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-01-01&to=2026-12-31").get_data(as_text=True)
    assert "odd-row" not in body
    assert "No expenses in this period." in body


def test_indian_digit_grouping_under_filter(client, user_a):
    add_expense(user_a, 1234567.5, "Food", "2026-03-10")
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert "₹12,34,567.50" in body


# ------------------------------------------------------------------ #
# Additional coverage: query parameter handling                       #
# ------------------------------------------------------------------ #

def test_duplicate_range_first_value_wins(client, user_a):
    sign_in(client, user_a)
    resp = client.get("/profile?range=this-month&range=all")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Period: All time" not in body
    i = body.index('aria-current="true"')
    assert "This month</a>" in body[i:i + 80]


@pytest.mark.parametrize("query", ["range=", "range=ALL", "range=This-Month", "range=bogus"])
def test_unknown_range_values_active_all_time_no_error(client, user_a, query):
    sign_in(client, user_a)
    resp = client.get(f"/profile?{query}")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'class="auth-error"' not in body
    i = body.index('aria-current="true"')
    assert "All time</a>" in body[i:i + 80]


def test_dates_without_custom_show_all_time_label(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?from=2026-01-01&to=2026-01-31").get_data(as_text=True)
    assert "Period: All time" in body


def test_preset_ignores_from_and_to(client, user_a):
    add_expense(user_a, 40, "Food", date.today().isoformat())
    sign_in(client, user_a)
    resp = client.get("/profile?range=this-month&from=bad&to=worse")
    assert resp.status_code == 200
    assert "₹40.00" in resp.get_data(as_text=True)


@pytest.mark.parametrize("query, message", [
    ("range=custom&from=2026-03-01", "Please choose both a start and an end date."),
    ("range=custom&from=&to=2026-03-31", "Please choose both a start and an end date."),
    ("range=custom&from=%20%20&to=2026-03-31", "Please choose both a start and an end date."),
    ("range=custom&from=2026-3-5&to=2026-03-31", "Please enter valid dates."),
    ("range=custom&from=20260305&to=2026-03-31", "Please enter valid dates."),
    ("range=custom&from=abc&to=2026-03-31", "Please enter valid dates."),
    ("range=custom&from=0000-01-01&to=2026-03-31", "Please enter valid dates."),
])
def test_more_invalid_ranges_return_400_with_message(client, user_a, query, message):
    sign_in(client, user_a)
    resp = client.get(f"/profile?{query}")
    assert resp.status_code == 400
    assert message in resp.get_data(as_text=True)


def test_custom_range_whitespace_is_trimmed(client, user_a):
    add_expense(user_a, 8, "Food", "2026-03-10")
    sign_in(client, user_a)
    resp = client.get("/profile", query_string={
        "range": "custom", "from": " 2026-03-01 ", "to": " 2026-03-31 "})
    assert resp.status_code == 200
    assert "₹8.00" in resp.get_data(as_text=True)


def test_custom_range_in_future_is_allowed(client, user_a):
    add_expense(user_a, 6, "Food", "2099-01-15")
    sign_in(client, user_a)
    resp = client.get("/profile?range=custom&from=2099-01-01&to=2099-12-31")
    assert resp.status_code == 200
    assert "₹6.00" in resp.get_data(as_text=True)


def test_sql_injection_echoed_escaped_and_nothing_deleted(client, user_a):
    add_expense(user_a, 5, "Food", "2026-03-10")
    sign_in(client, user_a)
    payload = "' OR 1=1 --"
    resp = client.get("/profile", query_string={
        "range": "custom", "from": payload, "to": "2026-03-31"})
    body = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert "Please enter valid dates." in body
    assert "&#39; OR 1=1 --" in body or "&apos; OR 1=1 --" in body
    assert "₹5.00" in body


def test_injection_in_to_field_escaped(client, user_a):
    sign_in(client, user_a)
    resp = client.get("/profile", query_string={
        "range": "custom", "from": "2026-03-01", "to": '"><script>x</script>'})
    body = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert "<script>x</script>" not in body


# ------------------------------------------------------------------ #
# Additional coverage: access, read-only, security                    #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("url", [
    "/profile?range=custom&from=2026-03-01&to=2026-03-31",
    "/profile?range=custom",
    "/profile",
])
def test_signed_out_redirects_for_any_query(client, tmp_db, url):
    resp = client.get(url)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_missing_user_redirects_with_custom_query(client, tmp_db):
    sign_in(client, 999)
    resp = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


@pytest.mark.parametrize("method", ["put", "delete", "patch"])
def test_other_methods_not_allowed(client, user_a, method):
    sign_in(client, user_a)
    assert getattr(client, method)("/profile?range=this-month").status_code == 405


def test_filtering_writes_nothing_to_database(client, user_a):
    add_expense(user_a, 5, "Food", "2026-03-10")
    sign_in(client, user_a)

    def snapshot():
        conn = db.get_db()
        try:
            return (conn.execute("SELECT * FROM expenses ORDER BY id").fetchall() and
                    [tuple(r) for r in conn.execute("SELECT * FROM expenses ORDER BY id")],
                    [tuple(r) for r in conn.execute("SELECT * FROM users ORDER BY id")])
        finally:
            conn.close()

    before = snapshot()
    client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31")
    client.get("/profile?range=custom&from=bad&to=bad")
    assert snapshot() == before


def test_filtering_does_not_change_session(client, user_a):
    sign_in(client, user_a)
    with client.session_transaction() as sess:
        before = dict(sess)
    client.get("/profile?range=this-month")
    with client.session_transaction() as sess:
        assert dict(sess) == before


def test_other_users_rows_hidden_in_every_preset(client, user_a, user_b):
    add_expense(user_b, 777, "Shopping", date.today().isoformat(), "secret-of-b")
    sign_in(client, user_a)
    for q in ("range=this-month", "range=last-3-months", "range=all"):
        body = client.get(f"/profile?{q}").get_data(as_text=True)
        assert "secret-of-b" not in body
        assert "₹777.00" not in body


def test_profile_user_info_unaffected_by_filter(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=2026-03-01&to=2026-03-31").get_data(as_text=True)
    assert "Asha Rao" in body
    assert "asha@example.com" in body
    assert "Member since" in body


def test_no_password_hash_in_filtered_response(client, user_a):
    sign_in(client, user_a)
    body = client.get("/profile?range=custom&from=bad&to=bad").get_data(as_text=True)
    assert "pbkdf2" not in body
    assert "secret123" not in body
