# Feature Spec: Profile Page

## Feature Overview

The profile page is a read-only account and spending summary for the signed-in user. It lives at `/profile` and shows who is signed in, when the account was created, how much the user has spent in total, how that spending is split across categories, and the most recent expenses.

It sits between login and the expense features. Login (see `.claude/specs/login-and-logout.md`) already sets `session["user_id"]` and `session["user_name"]`. This feature is the first page that uses the `login_required` decorator in a real route, and it reads from the `users` and `expenses` tables. Add, edit, and delete expense pages (Steps 7 to 9) are separate features and are not part of this page.

The `/profile` route is currently a placeholder that returns the plain text `"Profile page — coming in Step 4"` (`app.py`, `profile()`). Login keeps redirecting to `/`. The page is reached from a profile icon in the navbar that appears after sign-in (see FR-15).

## Problem Statement

A signed-in user has no page that shows their account. After login the user lands on the landing page (`/`), and the navbar only offers "Log out". There is no place to see the name and email on the account, or any summary of the expenses recorded under it. The `login_required` decorator exists in `app.py` but no route uses it, so the app has not yet shown that the session identifies a user.

The `expenses` table (`database/db.py`, `init_db()`) already holds per-user rows with `user_id`, `amount`, `category`, `date`, and `description`. The demo seed (`seed_db()`) adds 8 expenses for the demo user. Nothing reads them yet. The profile page is the first read path for that data.

## Goals & Expected Outcomes

- **A signed-in user can see their own account details.** `/profile` shows the name, email, and "Member since" date for the session user, and nothing about any other user.
- **A signed-in user can see their spending at a glance.** The page shows total spent, expense count, and top category. Each figure matches a direct `SUM`, `COUNT`, or `GROUP BY` query on the database for that user.
- **The category split is clear.** A table lists each category with its total and its share of total spending. Shares are shown to one decimal place.
- **Recent activity is visible.** The 10 most recent expenses are listed, newest first.
- **Signed-out visitors cannot see the page.** `GET /profile` without a session redirects to `/login` with `302`, and no account data is rendered.
- **Empty accounts look intentional.** A user with no expenses sees zero totals and a clear "No expenses yet." message, not blank tables or an error.
- **Existing behavior is preserved.** Registration, login, logout, the landing page, the terms and privacy pages, and `seed_db()` keep working.

## Functional Requirements

- **FR-1:** `/profile` must be decorated with the existing `login_required` decorator (`app.py`). A visitor with no `session["user_id"]` is redirected to `/login` with status `302`.
- **FR-2:** `/profile` must accept only `GET`. `POST /profile` returns `405 Method Not Allowed`.
- **FR-3:** The profile is always the signed-in user's own. The user id comes only from `session["user_id"]`. The route must not read an id from the URL, the query string, or the form.
- **FR-4:** If `session["user_id"]` does not match any row in `users`, the route calls `session.clear()` and redirects to `/login` with status `302`. It does not render the page.
- **FR-5:** The header shows the user's name as the page `<h1>`, the email address below it, and the line "Member since <Month YYYY>" (see FR-14 for the date format and the `NULL` case).
- **FR-6:** The page shows three stat cards in this order: "Total spent", "Expenses", and "Top category".
- **FR-7:** "Total spent" is the sum of all of the user's expense `amount` values, formatted with `format_currency` (see FR-13). An account with no expenses shows `₹0.00`.
- **FR-8:** "Expenses" is the number of the user's expense rows, shown as a plain integer. An account with no expenses shows `0`.
- **FR-9:** "Top category" is the category with the highest total for this user. If two categories have the same total, the one whose name sorts first alphabetically (case-sensitive, Python default ordering) wins. If the user has no expenses, the card shows the em dash `—`.
- **FR-10:** A "Spending by category" table follows the stats. It has the columns **Category**, **Total**, and **Share**. Rows are sorted by total descending, then by category name ascending. Each share is `total / grand_total * 100`, rounded to one decimal place and shown with a `%` sign, for example `42.3%`. The shares are not forced to sum to exactly 100.0%.
- **FR-11:** A "Recent expenses" table follows the category table. It has the columns **Date**, **Category**, **Description**, and **Amount**. It shows at most 10 rows, ordered by `date` descending, then `id` descending. A `NULL` description is shown as `—`.
- **FR-12:** When the user has no expenses, the category table and the recent expenses table are each replaced by the text "No expenses yet." (in a `<p class="empty-state">`). The table headers are not rendered in that case.
- **FR-13:** `format_currency(amount)` returns the rupee sign `₹`, the amount with thousands separators, and exactly two decimal places. Grouping is Indian: the last three integer digits form one group, and each group to the left has two digits. Examples: `0` → `₹0.00`, `12.5` → `₹12.50`, `1234.5` → `₹1,234.50`, `100000` → `₹1,00,000.00`, `1234567.891` → `₹12,34,567.89`. The amount is rounded half-up to two decimals before formatting. Negative amounts are not expected and are not validated here.
- **FR-14:** `format_date(value)` parses an ISO date string (`YYYY-MM-DD`) and returns it as `%d %b %Y`, for example `05 Mar 2026`. If parsing fails, the raw stored string is shown unchanged. `format_member_since(created_at)` parses `users.created_at` (SQLite `datetime('now')` format, `YYYY-MM-DD HH:MM:SS`, UTC) and returns `%B %Y`, for example `December 2026`. If `created_at` is `NULL` or does not parse, the line reads "Member since —".
- **FR-15:** When the user is signed in, the navbar in `templates/base.html` shows a profile icon link (`href` = `url_for('profile')`, `class="nav-profile"`, `aria-label="Profile"`) immediately before the existing "Log out" link. The icon is an inline SVG person glyph. When signed out, the navbar is unchanged.
- **FR-16:** Login is unchanged. A successful `POST /login` and a signed-in `GET /login` still redirect to `/` (`url_for("landing")`). The profile is reached through the navbar icon (FR-15).
- **FR-17:** The redirects for `GET /logout` (to `/`), `GET`/`POST /register` for signed-in visitors (to `/`), and the landing page are unchanged.
- **FR-18:** The page extends `base.html` and uses the existing design tokens in `static/css/style.css` (`--ink`, `--paper-card`, `--border`, `--accent`, `--font-display`, `--radius-md`). New styles go in a new "Profile" section of `static/css/style.css`. No inline `style=` attributes are added.
- **FR-19:** The page is read-only. No route on this page writes to the database, and no form is shown.
- **FR-20:** Every expense and user value is rendered with Jinja2 autoescaping. The `|safe` filter must not be used on any user-supplied value.

## Technical Requirements

### Components

| File | Change |
| --- | --- |
| `app.py` | Add `from datetime import datetime`. Add `format_currency(amount)`, `format_date(value)`, `format_member_since(created_at)`, and `summarize_categories(rows)` as module-level helpers in the "Validation" or a new "Profile helpers" block (see "Services & integrations"). Replace the `/profile` placeholder (`profile()`, currently `app.py:154-156`) with the real route. Keep `login()` and all other routes unchanged (FR-16). |
| `database/db.py` | Add `get_user_by_id(user_id)`, `get_category_totals(user_id)`, and `get_recent_expenses(user_id, limit)` (see "Services & integrations"). Add one index to `init_db()` (see "Data models"). `get_db`, `seed_db`, `get_user_by_email`, and `create_user` are unchanged. |
| `templates/profile.html` | **New.** Extends `base.html`. Renders the header, stat cards, category table, and recent expenses table, with the empty states from FR-12. |
| `templates/base.html` | In the `nav-links` block, add a profile icon link (`class="nav-profile"`) inside the `{% if session.user_id %}` branch, before the "Log out" link (FR-15). |
| `static/css/style.css` | Append a new "Profile" section (see "Routes / APIs" for the class list). Add a `@media (max-width: 600px)` rule that stacks the stat cards into one column. |
| `tests/test_profile.py` | **New.** Unit tests for the helpers and the new database functions, and route tests for `/profile`. See "Testing Requirements". |
| `tests/test_login.py` | **No change.** Login still redirects to `/` (FR-16). |

No other files change. `requirements.txt` stays the same. `seed_db()` is unchanged. Existing templates other than `base.html` are unchanged.

### Routes / APIs

| Method | Path | Request | Success response | Error responses |
| --- | --- | --- | --- | --- |
| GET | `/profile` | none (no query parameters are read) | `200`, renders `profile.html` | `302` to `/login` if signed out (FR-1) or if the session user no longer exists (FR-4). `405` for any other method. |
| POST | `/profile` | n/a | n/a | `405` |

The route handler:

```python
@app.route("/profile")
@login_required
def profile():
    user = get_user_by_id(session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    categories = get_category_totals(user["id"])
    summary = summarize_categories(categories)
    recent = get_recent_expenses(user["id"], limit=10)

    return render_template(
        "profile.html",
        user=user,
        member_since=format_member_since(user["created_at"]),
        summary=summary,
        recent=[
            {
                "date": format_date(row["date"]),
                "category": row["category"],
                "description": row["description"] or "—",
                "amount": format_currency(row["amount"]),
            }
            for row in recent
        ],
        categories=[
            {**c, "total_display": format_currency(c["total"]), "share": c["share"]}
            for c in summary["categories"]
        ],
    )
```

`summarize_categories(rows)` returns a dict with these keys:

- `total` (float, sum of category totals, rounded to 2 decimals)
- `count` (int, sum of category counts)
- `top_category` (str or `None`), chosen per FR-9
- `categories` (list of dicts `{"category", "total", "count", "share"}`), sorted per FR-10, where `share` is a float rounded to one decimal, or `0.0` when `total` is `0`

Markup contract for `templates/profile.html`:

- `<section class="profile-section">` wraps the page.
- `<header class="profile-header">` contains `<h1 class="profile-name">{{ user.name }}</h1>`, `<p class="profile-email">{{ user.email }}</p>`, and `<p class="profile-meta">Member since {{ member_since }}</p>`.
- `<div class="stats-grid">` contains three `<div class="stat-card">` elements. Each has `<span class="stat-label">` and `<span class="stat-value">`.
- The category table is `<div class="table-card"><table class="data-table">` inside a `<section>` with an `<h2>`.
- The recent table uses the same `table-card` and `data-table` classes.
- Empty states use `<p class="empty-state">`.

Name and email are shown with the stored values. They are not trimmed or changed at display time.

### Data models

**Schema change: one index, no new tables, no column changes.**

```sql
CREATE INDEX IF NOT EXISTS idx_expenses_user_date ON expenses (user_id, date);
```

Add this statement to the `executescript` block in `init_db()`, after the `expenses` table. The per-user queries in this feature filter on `user_id` and sort by `date`. Without the index, every profile load scans the whole table. The statement is additive and idempotent. Existing databases get the index the next time `init_db()` runs, and no data is changed.

**Existing data:** the demo user `demo@spendly.com` has 8 expenses from `seed_db()`. Those rows are enough to check every section of the page. No migration is needed.

**Columns read:**

- `users`: `id`, `name`, `email`, `created_at`
- `expenses`: `id`, `user_id`, `amount`, `category`, `date`, `description`

### Services & integrations

New helpers in `database/db.py` (each uses `get_db()`, closes the connection in `finally`, and uses `?` placeholders):

- `get_user_by_id(user_id)`: `SELECT id, name, email, created_at FROM users WHERE id = ?`. Returns the row or `None`. Does not return `password_hash`.
- `get_category_totals(user_id)`:
  ```sql
  SELECT category, SUM(amount) AS total, COUNT(*) AS count
  FROM expenses
  WHERE user_id = ?
  GROUP BY category
  ORDER BY total DESC, category ASC
  ```
  Returns a list of rows (may be empty). Each row is converted to a dict with `category`, `total` (rounded to 2 decimals), and `count`.
- `get_recent_expenses(user_id, limit)`:
  ```sql
  SELECT id, amount, category, date, description
  FROM expenses
  WHERE user_id = ?
  ORDER BY date DESC, id DESC
  LIMIT ?
  ```
  Returns a list of rows (may be empty).

New helpers in `app.py`, placed after `validate_registration` in the "Validation" section, or in a new "Profile helpers" section above the routes:

- `format_currency(amount)`: convert with `Decimal(str(amount)).quantize(Decimal("0.01"), ROUND_HALF_UP)`, split the integer part into Indian groups (last three digits, then pairs of two), and prefix `₹`. Make sure the FR-13 examples pass.
- `format_date(value)`: `datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y")`, falling back to `value` on `ValueError` or `TypeError`.
- `format_member_since(created_at)`: `datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S").strftime("%B %Y")`, falling back to `"—"` on `ValueError` or `TypeError` (includes `None`).
- `summarize_categories(rows)`: pure function, no database access. Input is the list returned by `get_category_totals`. Output as described in "Routes / APIs".

Existing helpers reused: `login_required` (`app.py`), `get_db()` (`database/db.py`), `format_*` helpers above. No new packages.

### Security

- **Scope by session only.** Every query takes `user_id` from `session["user_id"]`, bound with `?`. Nothing in the URL or form selects which user's data is shown (FR-3).
- **No password data.** `get_user_by_id` does not select `password_hash`, and the template never receives it.
- **Escaping.** Name, email, category, and description are rendered with Jinja2 autoescaping (FR-20). A name containing `<script>` must appear as text.
- **Session.** The page relies on the existing signed session cookie with `HttpOnly` and `SameSite=Lax` from the login feature. No change to cookie config.
- **Stale session.** A session whose user row is gone is cleared (FR-4), so the server does not keep a dead identity.
- **Logging.** The route does not log the name, email, or amounts.
- **Method.** Only `GET` is accepted, so the page has no write path for CSRF to target (FR-2).

## User Flow

### Main path: view profile after login

1. The visitor submits valid credentials on `/login` (`POST /login`).
2. The server sets the session and responds `302` to `/` (FR-16).
3. The browser requests `GET /profile`. `login_required` passes, and the route loads the user, the category totals, and the recent expenses.
4. The page shows:
   1. The header with the name, email, and "Member since".
   2. Three stat cards: total spent, expense count, and top category.
   3. The "Spending by category" table, sorted by total.
   4. The "Recent expenses" table, with up to 10 rows, newest first.
5. The navbar shows the profile icon and "Log out". The visitor clicks the icon to open `/profile`.

### Alternative path A: signed-out visitor opens the page

1. A visitor with no session requests `GET /profile`.
2. `login_required` responds `302` to `/login`. The login form is shown. No account data is sent.

### Alternative path B: signed-in user with no expenses

1. A user who has never recorded an expense opens `/profile`.
2. The header and the three stat cards render, with `₹0.00`, `0`, and `—`.
3. Both tables are replaced by "No expenses yet."

### Alternative path C: session for a deleted or missing user

1. A session refers to a `user_id` with no `users` row, for example after a database reset.
2. The route clears the session and responds `302` to `/login`. The navbar shows "Sign in" and "Get started" on the next page.

### Alternative path D: signed-in user clicks the profile icon in the navbar

1. The user clicks the profile icon in the navbar from any page.
2. The browser requests `GET /profile` and the page renders as in the main path.

### Alternative path E: more than 10 expenses

1. The user has 25 expenses.
2. The stat cards count all 25 and the category table includes all 25 in its totals.
3. The recent table shows only the 10 newest expenses.

## Edge Cases & Error Handling

| # | Scenario | Trigger | Expected behavior | Status | Message or display |
| --- | --- | --- | --- | --- | --- |
| 1 | Signed-out visitor | `GET /profile`, no session | Redirect to login | 302 | Login form (no profile data) |
| 2 | Session user missing | `session["user_id"]` has no `users` row | Clear session, redirect to login | 302 | Login form |
| 3 | Tampered cookie | Cookie edited by hand, signature invalid | Session treated as empty | 302 | Login form |
| 4 | No expenses | Valid user, zero `expenses` rows | Page renders with zero totals | 200 | `₹0.00`, `0`, `—`, "No expenses yet." in both tables |
| 5 | Only one category | All expenses in one category | Category table has one row at 100.0%. Top category is that category. | 200 | Normal display |
| 6 | Category tie | Two categories with equal totals | Sorted by name ascending. Top category is the alphabetically first. | 200 | Normal display |
| 7 | More than 10 expenses | 11 or more rows | Recent table shows 10, newest first. Totals include all rows. | 200 | Normal display |
| 8 | Same date, different ids | Two expenses on one date | Higher `id` appears first in the recent table | 200 | Normal display |
| 9 | `NULL` description | Expense with no description | Recent table shows `—` | 200 | `—` |
| 10 | `NULL` or bad `created_at` | Column is `NULL` or not in expected format | "Member since —" | 200 | "Member since —" |
| 11 | Unparseable expense date | Stored `date` not `YYYY-MM-DD` | Raw stored string is shown | 200 | Raw value |
| 12 | HTML in name | Name is `<script>alert(1)</script>` | Rendered as escaped text | 200 | Literal text, no script runs |
| 13 | Long name | 100-character name (the registration maximum) | Wraps inside the header. No horizontal scroll. | 200 | Full name |
| 14 | Amounts with many decimals | Stored `12.345` or `2.675` | Display rounded to two decimals | 200 | `₹12.35` and `₹2.68` (half-up) |
| 15 | Query string tries another user | `GET /profile?user_id=2` | Parameter ignored. Own profile shown. | 200 | Own profile |
| 16 | Wrong method | `POST /profile` | Method not allowed | 405 | Flask default page |
| 17 | Database error | SQLite error in a helper | Not caught. Flask default error page. | 500 | Flask default error page |
| 18 | Other user's data | Another user has expenses | Not included in any figure or table | 200 | Own data only |

## Validation & Business Rules

| Rule | Exact value | Enforced in |
| --- | --- | --- |
| Profile owner | Always `session["user_id"]`. No id is read from the request. | Server (`profile()`) |
| Access | Signed-in user only | Server (`login_required`) |
| Method | `GET` only | Server (route decorator) |
| Recent expense count | At most 10 rows | Server (`get_recent_expenses(..., limit=10)`) |
| Recent expense order | `date DESC, id DESC` | Server (SQL) |
| Category table order | `total DESC, category ASC` | Server (SQL and `summarize_categories`) |
| Top category | Highest total. Ties go to alphabetically first category. None when no expenses. | Server (`summarize_categories`) |
| Share | `round(total / grand_total * 100, 1)`, shown with `%`. `0.0` when grand total is `0`. | Server (`summarize_categories`) |
| Currency format | `₹` + thousands separators + exactly 2 decimals, half-up rounding | Server (`format_currency`) |
| Date format | `%d %b %Y` (e.g. `05 Mar 2026`). Fallback: raw value. | Server (`format_date`) |
| Member since format | `%B %Y` (e.g. `December 2026`). Fallback: `—`. | Server (`format_member_since`) |
| Missing description | Shown as `—` | Server (`profile()`) |
| Password data | Never selected or sent to template | Server (`get_user_by_id` SQL) |
| Amount validation | Not enforced on read. Positive amounts are enforced when expenses are added (Step 7, out of scope). | Not enforced here |
| Schema | `expenses` must have an index on `(user_id, date)` | Database (`init_db()`) |

## Acceptance Criteria

- [ ] `GET /profile` while signed out returns `302` with `Location` ending in `/login`.
- [ ] `GET /profile` while signed in returns `200`.
- [ ] `POST /profile` returns `405`.
- [ ] The page shows the signed-in user's name as the `<h1>` and their email address.
- [ ] The page shows "Member since" followed by a `Month YYYY` value, or "—" when `created_at` is `NULL`.
- [ ] For the demo user, "Total spent" equals the sum of the 8 seeded amounts (`₹316.45`), "Expenses" shows `8`, and "Top category" shows `Bills`.
- [ ] A user with no expenses sees `₹0.00`, `0`, and `—`, with "No expenses yet." in both tables.
- [ ] The category table lists each category once, sorted by total descending, with shares shown to one decimal and a `%` sign.
- [ ] The recent table shows at most 10 rows, newest date first.
- [ ] With 11 or more expenses, the stat totals include all rows, but the recent table shows only 10.
- [ ] Another user's expenses never appear in any figure or table.
- [ ] A `NULL` description is shown as `—`.
- [ ] A session whose `user_id` has no `users` row is cleared, and the response is `302` to `/login`.
- [ ] `format_currency(1234.5)` returns `₹1,234.50`, and `format_currency(0)` returns `₹0.00`.
- [ ] `format_date("2026-03-05")` returns `05 Mar 2026`, and an unparseable value is returned unchanged.
- [ ] A name containing `<script>` is rendered as escaped text.
- [ ] A successful `POST /login` still returns `302` with `Location` ending in `/`.
- [ ] A signed-in `GET /login` still returns `302` with `Location` ending in `/`.
- [ ] While signed in, the navbar shows a profile icon linking to `/profile`, placed before "Log out". While signed out, it shows "Sign in" and "Get started" and no icon.
- [ ] `GET /logout` still returns `302` to `/`.
- [ ] `POST /register` with valid data still returns `302` to `/login`.
- [ ] The index `idx_expenses_user_date` exists after `init_db()`, and running `init_db()` twice does not fail.
- [ ] `seed_db()` behavior is unchanged: one demo user and 8 expenses on an empty database.
- [ ] No SQL in `app.py` or `database/db.py` uses string formatting for values.
- [ ] `requirements.txt` is unchanged.
- [ ] `pytest` passes, including the existing registration and login tests (with the redirect update).

## Testing Requirements

Pytest and pytest-flask are in `requirements.txt`. The `tmp_db`, `app`, and `client` fixtures in `tests/conftest.py` are reused unchanged. Tests that need a user call `db.create_user(...)` and tests that need expenses insert rows with `db.get_db()` directly, as `tests/test_login.py` does for users. Test modules must not import `app` at the top level.

Expense rows in tests are inserted with:

```python
conn = db.get_db()
conn.execute(
    "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
    (user_id, amount, category, date_iso, description),
)
conn.commit()
conn.close()
```

### Unit tests: `tests/test_profile.py`

| Function | Input | Expected output |
| --- | --- | --- |
| `format_currency` | `0` | `"₹0.00"` |
| `format_currency` | `12.5` | `"₹12.50"` |
| `format_currency` | `1234.5` | `"₹1,234.50"` |
| `format_currency` | `1234567.891` | `"₹1,234,567.89"` |
| `format_currency` | `2.675` | `"₹2.68"` (half-up) |
| `format_date` | `"2026-03-05"` | `"05 Mar 2026"` |
| `format_date` | `"not-a-date"` | `"not-a-date"` |
| `format_member_since` | `"2026-12-29 17:39:00"` | `"December 2026"` |
| `format_member_since` | `None` | `"—"` |
| `format_member_since` | `"bogus"` | `"—"` |
| `summarize_categories` | `[]` | `total 0`, `count 0`, `top_category None`, `categories []` |
| `summarize_categories` | one row, total 50, count 2 | `total 50`, `count 2`, `top_category` is that row, share `100.0` |
| `summarize_categories` | two rows, totals 30 and 70 | Sorted 70 then 30. Shares `70.0` and `30.0`. Top is the 70 row. |
| `summarize_categories` | two rows, equal totals `"Food"` and `"Bills"` | Sorted `Bills` then `Food`. Top is `Bills`. |
| `summarize_categories` | total of 0 with one row (all amounts zero) | Share `0.0`. No division by zero. |

### Unit tests: database helpers (`tests/test_profile.py`)

| Function | Setup | Expected |
| --- | --- | --- |
| `get_user_by_id` | Create user | Returns row with `name`, `email`, `created_at`. Row has no `password_hash` key. |
| `get_user_by_id` | Id `999` | Returns `None` |
| `get_category_totals` | Expenses in 3 categories for user A, 1 expense for user B | Only user A's rows. Sorted by total desc. Count correct. |
| `get_category_totals` | No expenses | Returns `[]` |
| `get_recent_expenses` | 12 expenses for one user | `limit=10` returns 10 rows. First row is the newest date. |
| `get_recent_expenses` | Two expenses on the same date | Higher `id` comes first |
| `get_recent_expenses` | Expenses for two users | Only the requested user's rows |
| `init_db` | Run twice | No error. Index `idx_expenses_user_date` exists (query `sqlite_master`). |

### Route tests: `tests/test_profile.py`

| Test | Request | Expected |
| --- | --- | --- |
| Signed out redirects | `GET /profile`, no session | `302`; `Location` ends with `/login`; body has no user name |
| Signed in renders | Session with `user_id`, `GET /profile` | `200`; body contains the user name and email |
| Demo user totals | `seed_db()` on tmp DB, sign in as demo user, `GET /profile` | Body contains `₹316.45`, `Bills`, and `8` in the Expenses card |
| Empty account | Sign in with no expenses | `200`; body contains `₹0.00` and "No expenses yet." twice |
| Recent limit | 11 expenses, sign in | Body lists 10 recent rows, not 11 |
| Other user isolation | Two users with expenses; sign in as A | Body has no description or amount that belongs only to B |
| Missing user | Session `user_id = 999` | `302` to `/login`; `"user_id"` absent from session afterward |
| Query string ignored | Sign in as A, `GET /profile?user_id=B` | Body shows A's name, not B's |
| Method not allowed | `POST /profile` signed in | `405` |
| Escaping | User name `<script>x</script>` | Body contains `&lt;script&gt;` and not the raw tag |
| Navbar when signed in | Signed-in `GET /profile` | Body contains `href="/profile"` and `Log out` |
| Navbar when signed out | `GET /` signed out | Body contains "Sign in" and "Get started", no "Profile" link |

### Updates to `tests/test_login.py`

None. Login still redirects to `/`, so the existing login tests are unchanged.

### Manual checks

1. Run `python app.py`. Open `http://localhost:5001/profile` while signed out. The browser lands on `/login`.
2. Sign in as `demo@spendly.com` / `demo123`. The browser lands on `/`, and the navbar shows the profile icon and "Log out". Click the icon to open `/profile`.
3. Check the header shows "Demo User", `demo@spendly.com`, and a "Member since" line.
4. Check the stat cards show `₹316.45`, `8`, and `Bills`.
5. Check the category table has 7 rows (Food, Transport, Bills, Health, Entertainment, Shopping, Other), with shares that add up to about 100%.
6. Check the recent table has 8 rows for the demo user, newest first.
7. Check the navbar shows the profile icon and "Log out".
8. Sign out, then sign in as a user with no expenses. Check the empty states.
9. Resize the browser below 600px. The stat cards stack into one column, and the tables scroll inside `.table-card` rather than the page.

## Dependencies & Considerations

### Existing code this depends on

- Login (`.claude/specs/login-and-logout.md`): `session["user_id"]`, `session["user_name"]`, and `login_required` in `app.py`. The profile route is the first route to use `login_required`.
- Registration (`.claude/specs/registration.md`): creates the `users` rows and sets `created_at` through the column default.
- `database/db.py`: `init_db()`, `get_db()`, and the `users` and `expenses` tables.
- `seed_db()`: supplies the demo user's 8 expenses used in the manual checks and tests.
- `templates/base.html`: navbar change (FR-15) affects every page.

### Existing code this could break

- The `/profile` placeholder text is removed. Nothing else links to it or depends on that text.
- `templates/base.html` is shared by every page. The navbar change must be checked on the landing, terms, privacy, register, and login pages.
- `init_db()` now creates one more index. On a large `expenses` table, the first `init_db()` after deploy takes longer. This is one-time.

### New dependencies

- None. `datetime` is in the standard library. `flask`, `werkzeug`, and `sqlite3` are already in use.

### Migration, rollout, and backward compatibility

- Schema: one additive `CREATE INDEX IF NOT EXISTS`. No data is changed.
- Existing users can open the profile page immediately after deploy. Their data is read as stored.
- Rolling back means restoring the placeholder `profile()` and the navbar. The index can stay; it is harmless.

### Performance

- `get_category_totals` and `get_recent_expenses` both filter on `user_id` and use the new index (`user_id, date`). The category query groups all of the user's rows, so cost grows with the user's expense count. This is acceptable for a single-user-scale app.
- The page runs three queries plus one user lookup. Summary computation is done in Python on the category list, so there is no extra query for the stat cards.
- Recent expenses are limited to 10 at the SQL level (`LIMIT ?`), not in Python.

### Privacy

- The page shows the user's name and email to that user only. Nothing on the page is shown to other users.
- The response is not cached publicly. The app sends no `Cache-Control` header today, so private pages rely on the browser's default behavior. Adding `Cache-Control: no-store` to `/profile` is out of scope and listed under Open Questions.
- Amounts and descriptions are not logged.

### Code structure

- Keep the formatting and summary helpers in `app.py`, and the SQL helpers in `database/db.py`, consistent with the single-file route layout and the existing `database/` module. No blueprint.
- Keep `summarize_categories` free of database and Flask imports so it can be unit tested without a request context.

## Open Questions

1. **Currency grouping (resolved).** Indian grouping is used (`₹12,34,567.89`).
2. **Recent expenses on the profile page.** The spec includes a 10-row recent list here. The project plan places listing and summary features at Steps 5 and 6, which may own this table. Confirm whether the recent table stays on `/profile` or moves to a later step.
3. **Navbar profile icon (resolved).** FR-15 adds an icon link to `base.html`.
4. **Login redirect target (resolved).** Login keeps redirecting to `/`. The profile is reached through the navbar icon.
5. **Member since timezone.** `users.created_at` is stored in UTC by SQLite. The page shows the month and year in UTC. Confirm whether to convert to IST for display.
6. **Cache headers.** Confirm whether `/profile` should send `Cache-Control: no-store`, so a shared computer cannot show a previous user's page from the back button cache.
7. **Profile editing.** This spec is read-only. Confirm that changing name or password is a separate feature.
