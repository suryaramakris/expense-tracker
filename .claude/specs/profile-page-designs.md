# Feature Spec: Profile Page Designs

## Feature Overview

The profile page is a read-only account and spending summary for the signed-in user. It lives at `/profile` and shows the user's avatar initial, name, email, and "Member since" date. Below the header it shows three stat cards (total spent, expense count, top category), a per-category spending table, and a table of the 10 most recent expenses.

The page sits after login and before the expense features. Login (see `.claude/specs/login-and-logout.md`) already sets `session["user_id"]` and `session["user_name"]`. The `login_required` decorator exists in `app.py` but no route uses it yet. This page is the first real use of it, and the first page that reads from the `expenses` table.

Today `/profile` is a placeholder that returns the plain text `"Profile page — coming in Step 4"` (`app.py`, `profile()`). There is no profile template, no profile CSS, no profile icon in the navbar, and no database helpers for profile data. An earlier version of this page was built in commit `223b325` and removed in commit `80e8658` ("pp page rewind"). This spec rebuilds the page on the current codebase, with the design described below. Add, edit and delete expense pages are separate features and are not part of this spec.

## Problem Statement

A signed-in user has no page that shows their account. After sign-in they land on `/`, and the navbar only offers "Log out". There is no place to see the name and email on the account or any summary of the expenses recorded under it.

The `expenses` table (`database/db.py`, `init_db()`) already holds per-user rows. `seed_db()` adds 8 expenses for `demo@spendly.com`. Nothing reads them yet. Without this page, the session's user identity is never shown, and `login_required` is never exercised by a real route.

## Goals & Expected Outcomes

- **A signed-in user sees their own account details.** `/profile` shows name, email and "Member since" for the session user only.
- **A signed-in user sees their spending at a glance.** Total spent, expense count and top category each match a direct `SUM`, `COUNT` or `GROUP BY` on the database for that user.
- **The category split is clear.** A table lists each category with its total and share of spending, with shares to one decimal place.
- **Recent activity is visible.** The 10 newest expenses are listed, newest first.
- **Signed-out visitors cannot see the page.** `GET /profile` without a session redirects to `/login` with `302`, and no account data is sent.
- **Empty accounts look intentional.** A user with no expenses sees zero totals and "No expenses yet." in both tables.
- **The page matches the app's look.** It reuses the existing design tokens and typography from `static/css/style.css` and the `base.html` shell.
- **Existing behavior is preserved.** Registration, login, logout, the landing page, the terms and privacy pages and `seed_db()` keep working.

## Functional Requirements

- **FR-1:** `/profile` must be decorated with `login_required` (`app.py`). A visitor with no `session["user_id"]` is redirected to `/login` with status `302`.
- **FR-2:** `/profile` must accept only `GET`. `POST /profile` returns `405`.
- **FR-3:** The profile always belongs to the signed-in user. The user id comes only from `session["user_id"]`. The route must not read an id from the URL, query string or form.
- **FR-4:** If `session["user_id"]` matches no row in `users`, the route calls `session.clear()` and redirects to `/login` with `302`. It does not render the page.
- **FR-5:** The header shows an avatar circle containing the first letter of the name, uppercased. Next to it is the name as the page `<h1>`, the email below it, and the line "Member since <Month YYYY>" (FR-14 covers the date format and the `NULL` case).
- **FR-6:** Three stat cards appear in this order: "Total spent", "Expenses", "Top category". "Total spent" is the lead figure (`stat-card-lead`) and is visibly larger than the other two. The stats are separated by ruled lines, not boxed as cards.
- **FR-7:** "Total spent" is the sum of the user's expense amounts, formatted by `format_currency` (FR-13). With no expenses it shows `₹0.00`.
- **FR-8:** "Expenses" is the count of the user's expense rows as a plain integer. With no expenses it shows `0`.
- **FR-9:** "Top category" is the category with the highest total for this user. On a tie, the name that sorts first (Python default string ordering) wins. With no expenses it shows `—`.
- **FR-10:** A "Spending by category" section follows the stats. Its table has columns **Category**, **Total** and **Share**. Rows sort by total descending, then category name ascending. Share is `total / grand_total * 100`, rounded to one decimal and shown with a `%` sign, for example `42.3%`. Shares are not adjusted to force a sum of 100.0%. Above the table, a full-width bar (`<svg class="spend-bar">`) shows one segment per category in the same order, sized by total. It is `aria-hidden`, because the table states the same figures, and is left out when the total is 0. Each table row has a matching color swatch beside the category name.
- **FR-11:** A "Recent expenses" section follows the category table. Its table has columns **Date**, **Category**, **Description** and **Amount**. It shows at most 10 rows, ordered by `date` descending, then `id` descending. A `NULL` description shows as `—`.
- **FR-12:** When the user has no expenses, each section's table is replaced by `<p class="empty-state">No expenses yet.</p>`. No table headers are rendered in that case.
- **FR-13:** `format_currency(amount)` returns `₹`, the amount with Indian digit grouping, and exactly two decimals. Examples: `0` → `₹0.00`, `12.5` → `₹12.50`, `1234.5` → `₹1,234.50`, `100000` → `₹1,00,000.00`, `1234567.891` → `₹12,34,567.89`. Rounding is half-up to two decimals before formatting. Negative amounts are not validated here.
- **FR-14:** `format_date(value)` parses `YYYY-MM-DD` and returns `%d %b %Y` (for example `05 Mar 2026`). If parsing fails, the raw stored string is shown. `format_member_since(created_at)` parses SQLite `YYYY-MM-DD HH:MM:SS` (UTC) and returns `%B %Y` (for example `December 2026`). If `created_at` is `NULL` or does not parse, the line reads "Member since —".
- **FR-15:** When signed in, the navbar in `templates/base.html` shows a profile icon link immediately before the existing "Log out" link: `href="{{ url_for('profile') }}"`, `class="nav-profile"`, `aria-label="Profile"`. The icon is an inline SVG person glyph. The name from `session["user_name"]` is shown under it in `<span class="nav-user-name">`, cut off with an ellipsis if too long. The icon stays visible on phones. When signed out, the navbar is unchanged.
- **FR-16:** A successful `POST /login` and a signed-in `GET /login` redirect to `url_for("profile")`.
- **FR-17:** Redirects for `GET /logout`, `GET`/`POST /register` for signed-in visitors, and the landing page are unchanged.
- **FR-18:** The page extends `base.html`. New styles go in a new "Profile" section of `static/css/style.css`, using the existing tokens (`--ink`, `--ink-muted`, `--paper-card`, `--border`, `--accent`, `--accent-light`, `--font-display`, `--radius-md`). New tokens are `--font-figures`, for amounts in columns, and one `--cat-*` color for each of the seven categories. No inline `style=` attributes.
- **FR-19:** The page is read-only. It contains no form and no route on it writes to the database.
- **FR-20:** All user-supplied values (name, email, category, description) are rendered with Jinja2 autoescaping. The `|safe` filter must not be used on them.
- **FR-21:** On viewports 600px wide or narrower, the three stat cards stack into one column.

## Technical Requirements

### Components

| File | Change |
| --- | --- |
| `app.py` | Add `from datetime import datetime` and `from decimal import ROUND_HALF_UP, Decimal`. Add `format_currency`, `format_date`, `format_member_since` and `summarize_categories` as module-level helpers in a new "Profile helpers" section placed above the routes. Replace the placeholder `profile()` with the real route. No other route changes. |
| `database/db.py` | Add `get_user_by_id`, `get_category_totals` and `get_recent_expenses`. Add one index to the `executescript` block in `init_db()`. `get_db`, `seed_db`, `get_user_by_email` and `create_user` are unchanged. |
| `templates/profile.html` | **New.** Extends `base.html`. Renders header, stat cards, category section and recent section. |
| `templates/base.html` | Add the profile icon link inside the `{% if session.user_id %}` branch, with the user's name under it, before "Log out" (FR-15). |
| `static/css/style.css` | Add the new tokens, the navbar profile styles, and a "Profile" section before "Responsive". Keep `.nav-profile` visible at 600px and below. Add a `@media (max-width: 600px)` rule for the stat grid (FR-21). |
| `tests/test_profile.py` | **New.** Unit tests for helpers and database functions, and route tests for `/profile`. |

No other files change. `requirements.txt` is unchanged. `seed_db()` is unchanged.

### Routes / APIs

| Method | Path | Request | Success | Errors |
| --- | --- | --- | --- | --- |
| GET | `/profile` | none; no query parameters are read | `200`, renders `profile.html` | `302` to `/login` if signed out (FR-1) or user missing (FR-4). `405` for other methods. |
| POST | `/profile` | n/a | n/a | `405` |

Route handler:

```python
@app.route("/profile")
@login_required
def profile():
    user = get_user_by_id(session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    summary = summarize_categories(get_category_totals(user["id"]))
    recent = get_recent_expenses(user["id"], limit=10)

    return render_template(
        "profile.html",
        user=user,
        initial=user["name"][:1].upper(),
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
    )
```

`summarize_categories(rows)` is pure (no database access). It takes the list returned by `get_category_totals` and returns a dict:

- `total`: float, sum of category totals, rounded to 2 decimals
- `count`: int, sum of category counts
- `top_category`: str or `None`, chosen per FR-9
- `top_display`: `top_category` or `"—"`
- `total_display`: `format_currency(total)`
- `categories`: list of dicts `{"category", "total", "total_display", "count", "share", "offset", "css_class"}`, sorted per FR-10. `offset` is the sum of the totals before it, used to place the bar segment. `css_class` is `cat-<name>` for the seven known categories and `cat-other` for anything else. `share` is a float rounded to one decimal, or `0.0` when `total` is `0`.

Pass `summary` (the whole dict) to the template and read the fields from it. Do not pass a second copy of the same values.

Markup contract for `templates/profile.html`:

- `<section class="profile-section"><div class="profile-container">` wraps the page.
- `<header class="profile-header">` contains `<div class="profile-avatar" aria-hidden="true">{{ initial }}</div>`, then `<div class="profile-identity">` with `<h1 class="profile-name">`, `<p class="profile-email">` and `<p class="profile-meta">Member since {{ member_since }}</p>`.
- `<div class="stats-grid">` contains three `<div class="stat-card">`, the first also with `stat-card-lead`, each with `<span class="stat-label">` and `<span class="stat-value">`.
- Each block is `<section class="profile-block">` with `<h2 class="profile-block-title">`.
- Tables are `<div class="table-card"><table class="data-table">`. Numeric columns use `class="num"`.
- Empty states use `<p class="empty-state">`.
- Name and email display the stored values, untrimmed.

### Data models

**One index added. No new tables. No column changes.**

```sql
CREATE INDEX IF NOT EXISTS idx_expenses_user_date ON expenses (user_id, date);
```

Add this to the `executescript` block in `init_db()`, after the `expenses` table. The per-user queries filter on `user_id` and sort by `date`, so the index avoids a full table scan. It is idempotent, and existing databases pick it up on the next `init_db()` run without data changes.

**Existing data:** the demo user `demo@spendly.com` has 8 seeded expenses, enough to check every section. No migration is needed.

**Columns read:**
- `users`: `id`, `name`, `email`, `created_at`
- `expenses`: `id`, `user_id`, `amount`, `category`, `date`, `description`

### Services & integrations

New functions in `database/db.py`. Each uses `get_db()`, closes the connection in `finally`, and uses `?` placeholders.

- `get_user_by_id(user_id)`: `SELECT id, name, email, created_at FROM users WHERE id = ?`. Returns the row or `None`. Must not select `password_hash`.
- `get_category_totals(user_id)`:
  ```sql
  SELECT category, SUM(amount) AS total, COUNT(*) AS count
  FROM expenses
  WHERE user_id = ?
  GROUP BY category
  ORDER BY total DESC, category ASC
  ```
  Returns a list of dicts with `category`, `total` (rounded to 2 decimals) and `count`. The list may be empty.
- `get_recent_expenses(user_id, limit)`:
  ```sql
  SELECT id, amount, category, date, description
  FROM expenses
  WHERE user_id = ?
  ORDER BY date DESC, id DESC
  LIMIT ?
  ```
  Returns a list of rows. The list may be empty.

New helpers in `app.py`:

- `format_currency(amount)`: `Decimal(str(amount)).quantize(Decimal("0.01"), ROUND_HALF_UP)`, split the integer part into Indian groups (last three digits, then pairs), prefix `₹`. Must satisfy the FR-13 examples.
- `format_date(value)`: `datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y")`. Returns `value` unchanged on `ValueError` or `TypeError`.
- `format_member_since(created_at)`: `datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S").strftime("%B %Y")`. Returns `"—"` on `ValueError` or `TypeError` (includes `None`).
- `summarize_categories(rows)`: as described under "Routes / APIs". Compute `share` as `Decimal(str(total)) / Decimal(str(grand_total)) * 100`, quantized to `Decimal("0.1")` with `ROUND_HALF_UP`, then convert to float.

Reused existing code: `login_required`, `get_db()`, `base.html`, the CSS tokens. No new packages.

### Security

- **Scope by session only.** Every query binds `session["user_id"]` with `?`. No URL or form input selects the user (FR-3).
- **No password data.** `get_user_by_id` does not select `password_hash`, and the template never receives it.
- **Escaping.** Autoescaping applies to all user values (FR-20).
- **Session.** Uses the existing signed session cookie (`HttpOnly`, `SameSite=Lax`). No cookie config changes.
- **Stale session.** A session whose user row is gone is cleared (FR-4).
- **Logging.** The route does not log names, emails or amounts.
- **Method.** Only `GET` is accepted, so the page has no write path (FR-2, FR-19).

## User Flow

### Main path: open profile from the navbar

1. The user signs in on `/login` and is redirected to `/profile` (FR-16).
2. The navbar now shows the profile icon and "Log out".
3. The user clicks the profile icon. The browser requests `GET /profile`.
4. `login_required` passes. The route loads the user, category totals and recent expenses.
5. The page shows, in order: the header (avatar, name, email, "Member since"), three stat cards, the "Spending by category" table, and the "Recent expenses" table with up to 10 rows.

### Alternative path A: signed-out visitor

1. No session exists. `GET /profile` returns `302` to `/login`.
2. The login form is shown. No account data is sent.

### Alternative path B: signed-in user with no expenses

1. The header and stat cards render with `₹0.00`, `0` and `—`.
2. Both sections show "No expenses yet." in place of a table.

### Alternative path C: session for a missing user

1. The session holds a `user_id` with no `users` row, for example after a database reset.
2. The route clears the session and returns `302` to `/login`. The navbar shows "Sign in" and "Get started" afterwards.

### Alternative path D: more than 10 expenses

1. The user has 25 expenses.
2. Stat cards and the category table include all 25.
3. The recent table shows only the 10 newest.

## Edge Cases & Error Handling

| # | Scenario | Trigger | Expected behavior | Status | Display |
| --- | --- | --- | --- | --- | --- |
| 1 | Signed-out visitor | `GET /profile`, no session | Redirect to login | 302 | Login form |
| 2 | Session user missing | `user_id` has no `users` row | Clear session, redirect | 302 | Login form |
| 3 | Tampered cookie | Invalid signature | Treated as signed out | 302 | Login form |
| 4 | No expenses | Zero expense rows | Zero totals rendered | 200 | `₹0.00`, `0`, `—`, empty states |
| 5 | One category only | All expenses in one category | One row at `100.0%`; top category is that category | 200 | Normal |
| 6 | Category tie | Equal totals | Name sorted ascending wins top spot and order | 200 | Normal |
| 7 | More than 10 expenses | 11 or more rows | Recent shows 10; totals include all | 200 | Normal |
| 8 | Same date | Two expenses on one date | Higher `id` first | 200 | Normal |
| 9 | `NULL` description | No description | `—` | 200 | `—` |
| 10 | `NULL` or bad `created_at` | Missing or wrong format | "Member since —" | 200 | "Member since —" |
| 11 | Unparseable expense date | Not `YYYY-MM-DD` | Raw string shown | 200 | Raw value |
| 12 | HTML in name | `<script>alert(1)</script>` | Escaped text | 200 | Literal text |
| 13 | Long name | 100 characters (registration max) | Wraps in header; no horizontal scroll | 200 | Full name |
| 14 | Many decimals | Stored `12.345`, `2.675` | Half-up to two decimals | 200 | `₹12.35`, `₹2.68` |
| 15 | Query string | `GET /profile?user_id=2` | Parameter ignored | 200 | Own profile |
| 16 | Wrong method | `POST /profile` | Not allowed | 405 | Flask default |
| 17 | Database error | SQLite error in a helper | Not caught | 500 | Flask default |
| 18 | Other users' data | Another user has expenses | Excluded from every figure | 200 | Own data only |

## Validation & Business Rules

- **Display rounding:** amounts are half-up to two decimals for display only. Stored values are not changed. Enforced in `format_currency` (server).
- **Share rounding:** one decimal, half-up, computed with `Decimal` (not Python `round`, which rounds half-to-even). Enforced in `summarize_categories` (server).
- **Ownership:** a profile is only ever rendered for `session["user_id"]`. Enforced in the route (server) and in SQL `WHERE user_id = ?`.
- **Sort orders:** category rows by total desc, name asc. Recent expenses by date desc, id desc. Enforced in SQL (database).
- **Recent limit:** exactly 10 rows maximum. Enforced in SQL `LIMIT` (database).
- **Read-only:** only `GET` is allowed. Enforced by the route decorator (server).

## Acceptance Criteria

- [ ] `GET /profile` while signed out returns `302` with `Location` ending in `/login`.
- [ ] `POST /profile` returns `405`.
- [ ] Signed in as `demo@spendly.com`, `/profile` shows name "Demo User", email `demo@spendly.com`, and an avatar with the letter `D`.
- [ ] The three stat cards for the demo user match `SELECT SUM(amount), COUNT(*)` for that user.
- [ ] "Top category" for the demo user matches the top row of `get_category_totals`.
- [ ] The category table is sorted by total descending, with shares to one decimal and a `%` sign.
- [ ] The recent table has at most 10 rows, newest first.
- [ ] A user with no expenses sees `₹0.00`, `0`, `—` and "No expenses yet." in both sections, with no table headers rendered.
- [ ] `format_currency` returns the exact FR-13 example outputs.
- [ ] `format_member_since(None)` returns `"—"`, and the rendered line reads "Member since —".
- [ ] A session with a `user_id` that does not exist is cleared and redirected to `/login`.
- [ ] The navbar shows the profile icon (`class="nav-profile"`, `aria-label="Profile"`) with the user's name under it only when signed in.
- [ ] The category bar has one segment per category, and is absent when the user has no expenses.
- [ ] A name containing `<script>` renders as escaped text.
- [ ] The password hash never appears in the page HTML.
- [ ] At 600px width or less, the stat cards stack in one column.
- [ ] Signing in, or opening `/login` while signed in, redirects to `/profile`.
- [ ] Logout, registration and landing still behave as before (existing tests pass).
- [ ] `idx_expenses_user_date` exists after `init_db()` runs, and running `init_db()` twice raises no error.

## Testing Requirements

### Setup

Use the existing `tmp_db` and `app` fixtures in `tests/conftest.py`. Do not import `app` at module top level. Create test users with `db.create_user` and expenses with direct `INSERT` statements, as `tests/test_login.py` does. Log in by setting `session["user_id"]` through `client.session_transaction()`.

### Unit tests: `tests/test_profile.py`

- `format_currency`: `0` → `₹0.00`; `12.5` → `₹12.50`; `1234.5` → `₹1,234.50`; `100000` → `₹1,00,000.00`; `1234567.891` → `₹12,34,567.89`; `12.345` → `₹12.35`; `2.675` → `₹2.68`.
- `format_date`: `"2026-03-05"` → `"05 Mar 2026"`; `"bad"` → `"bad"`; `None` → `None`.
- `format_member_since`: `"2026-12-29 21:52:19"` → `"December 2026"`; `None` → `"—"`; `"nope"` → `"—"`.
- `summarize_categories`: empty list gives `total` 0, `count` 0, `top_category` None, `categories` []. Tie-break by name. Share is `0.0` when total is 0.
- `get_user_by_id`: returns row without `password_hash`; returns `None` for unknown id.
- `get_category_totals`: totals and counts match hand-computed values; sort order correct.
- `get_recent_expenses`: respects `limit`; ordering with equal dates uses `id` desc.

### Route tests

- Signed out: `GET /profile` → `302` to `/login`.
- `POST /profile` → `405`.
- Signed in with seeded expenses: `200`; body contains the name, email and stat values.
- Signed in with no expenses: `200`; body contains "No expenses yet." twice and `₹0.00`.
- Session `user_id` with no row: `302` to `/login`; session no longer contains `user_id`.
- Query string `?user_id=other` is ignored.
- Name with `<script>` is escaped in the response body.
- Navbar contains `nav-profile` and `nav-user-name` when signed in and not when signed out.
- Index exists: query `sqlite_master` after `init_db()`.

### Manual checks

1. Sign in as `demo@spendly.com` / `demo123`. Click the profile icon. Confirm the layout, avatar, stats and both tables.
2. Resize the browser below 600px. Confirm the stat cards stack.
3. Sign out and load `/profile` directly. Confirm redirect to login.
4. Register a new account, sign in, and open the profile. Confirm the empty state.

## Dependencies & Considerations

### Existing code this depends on
- `login_required`, `session["user_id"]` and `session["user_name"]` (`app.py`).
- `get_db()` and the `users` and `expenses` tables (`database/db.py`).
- `base.html` navbar block and the CSS tokens in `static/css/style.css`.
- `seed_db()` demo data.

### Existing code this could break
- The `base.html` navbar change affects every page. Only the signed-in branch changes.
- `init_db()` runs at import time, so the new index statement must be idempotent.

### New dependencies
None. The implementation uses `decimal`, `datetime` and the existing Flask and Jinja2 setup.

### Migration, rollout and backward compatibility
- No data migration. The index is created on the next `init_db()` run.
- Existing routes and templates keep their behavior.

### Performance
- The per-user queries are bounded by the composite index. The recent query is capped by `LIMIT 10`. The category query scans only the user's rows.

### Privacy
- The page shows only the signed-in user's data. Nothing is logged.

### Trade-offs accepted
- Shares are shown to one decimal and are not forced to sum to 100.0%.
- Top-category ties resolve alphabetically, not by count or recency.

## Open Questions

None. Resolved before implementation:

1. **Look:** ledger style, with ruled lines, a large total and a category bar, instead of the three equal cards from commit `223b325`.
2. **Base branch:** built on `feature/profile-page-designs-2`, reusing the backend code from `223b325`.
3. **Avatar:** the initial-letter avatar is kept.
4. **Navbar:** the user's name is shown under the profile icon.
