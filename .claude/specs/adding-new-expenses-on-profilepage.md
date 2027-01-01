# Feature Spec: Adding New Expenses from the Profile Page

## Feature Overview

A signed-in user can record a new expense without leaving the profile page. The profile page gets an **Add expense** button. It opens a form at `/expenses/add` with four fields: amount, category, date and an optional description. When the form is saved, the user returns to `/profile` and sees the new expense in the totals and in "Recent expenses".

This is roadmap Step 7 ("Add expense", `app.py`). It replaces the placeholder route `add_expense()`, which currently returns plain text. Editing and deleting expenses (Steps 8 and 9) are out of scope.

The form is for signed-in users only and writes only to the `expenses` table, for the signed-in user's id.

## Problem Statement

`/profile` shows spending that the user can only read. `app.py` has no route that writes an expense. `add_expense()` in `app.py` returns the text `"Add expense — coming in Step 7"`, and the profile template has no link to it. Users have no way to record spending, so the totals and tables stay at whatever the seed data contains.

The table `expenses` already exists with `user_id`, `amount`, `category`, `date` and `description` columns, and `database/db.py` already has the connection helper `get_db()`. Nothing needs a schema change.

## Goals & Expected Outcomes

- **A user can record an expense in one form.** A valid submission creates exactly one row in `expenses` for the signed-in user.
- **The profile reflects the new expense.** After saving, the new expense is counted in the all-time totals and, if it is among the 10 newest, shown in "Recent expenses".
- **Invalid input is explained, not stored.** Every validation failure returns `400`, shows one specific message and writes nothing.
- **The form is easy to complete.** Today's date is pre-filled, and the category is a fixed list, so the user never types a category name.
- **Existing behavior is preserved.** `/profile`, `/login`, `/register` and the existing tests behave as before.

## Functional Requirements

### Entry point

- **FR-1:** The profile page must show an **Add expense** link, styled as a button, inside the profile card (`.profile-cover`), directly below the stats grid. It links to `url_for('add_expense')`, which is `/expenses/add`. It is not placed in the "Recent expenses" block.
- **FR-2:** The link must be a plain `<a>`, so it works without JavaScript.

### Showing the form

- **FR-3:** `GET /expenses/add` must render `templates/add_expense.html` for a signed-in user, with status `200`.
- **FR-4:** The form must have these fields, in this order:
  1. **Amount** (`name="amount"`, `type="number"`, `inputmode="decimal"`, `step="0.01"`, `min="0.01"`, required). It is the first field and uses the largest type size on the form.
  2. **Category** (`name="category"`, a `<select>`, required). Its options are, in order, the values of `CATEGORIES` in `app.py`: `Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`. The first option is an empty placeholder, "Choose a category", with `value=""` and `disabled selected`.
  3. **Date** (`name="date"`, `type="date"`, required). It defaults to `date.today().isoformat()`.
  4. **Description** (`name="description"`, `type="text"`, optional, `maxlength="200"`).
- **FR-5:** The page must have a submit button labelled **Add expense** (class `btn-submit`) and a **Cancel** link back to `/profile`.
- **FR-6:** Every field must have a visible `<label>` linked by `for`/`id`.

### Saving the expense

- **FR-7:** `POST /expenses/add` must read `amount`, `category`, `date` and `description` from `request.form` only. No other field may be read or stored.
- **FR-8:** Each value is trimmed before validation (`.strip()`). `description` is stored as `NULL` when it is empty after trimming.
- **FR-9:** On success the route inserts one row into `expenses` with `user_id = session["user_id"]`, `amount` rounded to two decimals, `category`, `date` and `description`. It then returns `302` to `/profile`. The insert and the redirect happen only after all validation has passed.
- **FR-10:** The new row must be written through `get_db()` and a parameterised `INSERT`, in a new helper `create_expense(user_id, amount, category, date, description)` in `database/db.py`. The helper commits and closes its connection, as `create_user` does.
- **FR-11:** On a validation failure the route must re-render `add_expense.html` with status `400`. The form must keep the submitted `amount`, `category`, `date` and `description`, and show the first error message above the form. Nothing is written to the database.
- **FR-12:** `/expenses/add` must require a signed-in user with the existing `login_required` decorator. A signed-out request redirects to `/login` with `302`.
- **FR-13:** A missing user record (session id not in `users`) must clear the session and redirect to `/login`, as `profile()` does. Implement this with the same check, by calling `get_user_by_id(session["user_id"])` before inserting.
- **FR-14:** The route must accept only `GET` and `POST`. Other methods return `405`.

### Unchanged behavior

- **FR-15:** `profile()`, `login()`, `register()`, `landing()`, the terms and privacy routes and the `/logout` route must not change.
- **FR-16:** The `edit_expense` and `delete_expense` placeholder routes must stay as they are.

## Technical Requirements

### Components

| File | Change |
| --- | --- |
| `app.py` | Change the import from `decimal` to also include `InvalidOperation`. Import `create_expense` from `database.db`. Add constants `CATEGORIES`, `AMOUNT_MAX` and `DESCRIPTION_MAX`, and helper `validate_expense(...)` in the "Validation" section, after `validate_registration`. Replace the `add_expense()` placeholder with the route that handles `GET` and `POST`. `profile()` and every other route stay unchanged. |
| `database/db.py` | Add `create_expense(user_id, amount, category, date, description)` returning the new row id. |
| `templates/add_expense.html` | **New.** Extends `base.html`. |
| `templates/profile.html` | Add the **Add expense** link inside the profile card, after the stats grid (FR-1). |
| `static/css/style.css` | Add an "Add expense" section before the existing `@media` rules, plus phone rules. Use existing tokens only. |
| `tests/test_add_expense.py` | **New.** Tests for this feature. |

No other files change. `static/js/main.js`, `requirements.txt` and `templates/base.html` stay as they are.

### Routes / APIs

| Method | Path | Request | Response |
| --- | --- | --- | --- |
| GET | `/expenses/add` | none | `200` with the form. `302` to `/login` if signed out or the user is missing. |
| POST | `/expenses/add` | Form fields `amount`, `category`, `date`, `description` | `302` to `/profile` on success. `400` with the form and one error message on validation failure. `302` to `/login` if signed out or the user is missing. |
| other | `/expenses/add` | n/a | `405` |

The route name stays `add_expense`, so `url_for('add_expense')` works.

### Validation helper

Add to the "Validation" section of `app.py`, next to `validate_registration`:

```python
CATEGORIES = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]
AMOUNT_MAX = Decimal("1000000.00")
DESCRIPTION_MAX = 200


def validate_expense(amount, category, date_value, description):
    """Return (amount_decimal, error). On success error is None and amount is
    a Decimal rounded to two places. Expects trimmed inputs."""
    if not amount:
        return None, "Amount is required."
    try:
        value = Decimal(amount)
    except InvalidOperation:
        return None, "Please enter a valid amount."
    if not value.is_finite() or value != value.quantize(Decimal("0.01")):
        return None, "Please enter a valid amount."
    if value <= 0:
        return None, "Amount must be greater than zero."
    if value > AMOUNT_MAX:
        return None, "Amount must be ₹10,00,000.00 or less."
    if category not in CATEGORIES:
        return None, "Please choose a category from the list."
    if not date_value:
        return None, "Date is required."
    parsed = parse_iso_date(date_value)
    if parsed is None:
        return None, "Please enter a valid date."
    if parsed > date.today():
        return None, "Date cannot be in the future."
    if len(description) > DESCRIPTION_MAX:
        return None, "Description must be 200 characters or fewer."
    return value, None
```

`parse_iso_date` already exists in `app.py` and is reused. Rounding: the check `value != value.quantize(...)` rejects more than two decimal places instead of rounding silently, so `12.345` is an error.

### Data models

No schema change and no migration. The existing table is used as is:

```sql
-- expenses (already exists in database/db.py)
id          INTEGER PRIMARY KEY AUTOINCREMENT
user_id     INTEGER NOT NULL REFERENCES users(id)
amount      REAL NOT NULL
category    TEXT NOT NULL
date        TEXT NOT NULL          -- YYYY-MM-DD
description TEXT                   -- NULL when empty
created_at  TEXT DEFAULT (datetime('now'))
```

Store `amount` as `float(value)`, which is the value already rounded to two places. `date` is stored in `YYYY-MM-DD`, as `parse_iso_date` requires.

### Services & integrations

No external services and no new packages.

Helper for `database/db.py`:

```python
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
```

Reuse these existing helpers unchanged: `login_required`, `get_user_by_id`, `parse_iso_date`, `format_date`, `get_db`.

### Template and styles

`templates/add_expense.html` follows `register.html`: `{% extends "base.html" %}`, a `<section class="auth-section">` with an `.auth-container`, an `.auth-header` with `<h1 class="auth-title">Add an expense</h1>` and a subtitle, and the form inside an `.auth-card`. The error uses `<div class="auth-error">`. The form posts to `url_for('add_expense')`.

Style rules:

- Use existing tokens only (`--ink`, `--ink-muted`, `--accent`, `--paper-card`, `--border`, `--radius-*`, `--font-display`, `--font-body`). No inline `style=` attributes and no new colours.
- The amount input has `font-family: var(--font-display)` at `2.25rem` and is full width. The other fields use the existing `.form-input`.
- The `<select>` uses the `.form-input` look, with the same height and border as the text inputs.
- `.profile-add` (the profile link) uses the `.btn-submit` look at about 0.9rem, with `display: inline-block`, no full width.
- The "Recent expenses" title row is a flex row with `justify-content: space-between` and `align-items: center`. It wraps at 600px and below.
- Focus: inputs, the select, the button and the links get `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }`.
- At 600px and below the form stays single-column, and the page must not scroll horizontally at 360px.

### Security

- **SQL injection:** every value reaches SQL only through `?` placeholders in `create_expense`.
- **Escaping:** values the user typed are re-rendered inside quoted attributes and text. Rely on Jinja2 autoescaping. Do not use `|safe`.
- **Access:** `user_id` comes only from `session["user_id"]`. The form has no user id field, and any `user_id` posted is ignored.
- **Input bounds:** amount range, category whitelist, date format and description length are all enforced on the server.
- **CSRF:** the app has no CSRF protection, and this spec adds none, since it would need a new package (see Open Questions). The POST changes data, so the CSRF gap applies to it.
- **Sessions and passwords:** no change.

## User Flow

### Main path: add an expense

1. The user signs in and lands on `/profile`.
2. The user clicks **Add expense** below the stats in the profile card. The browser requests `/expenses/add`.
3. The form shows, with today's date filled in and the amount field focused.
4. The user types `250`, chooses **Food**, keeps today's date and types "Lunch with team" in the description.
5. The user clicks **Add expense**. The browser posts the form.
6. The server validates the values, inserts the row and returns `302` to `/profile`.
7. The profile page reloads with the new expense included in the totals and, if it is among the 10 newest, in "Recent expenses".

### Alternative path A: invalid input

1. The user leaves the amount blank and clicks **Add expense**. The browser blocks the submit because the field is `required`. If JavaScript or client checks are bypassed, the server returns `400` with "Amount is required."
2. The server returns `400`. The form keeps the values the user entered and shows one message above it. Nothing is written.

### Alternative path B: cancel

1. The user clicks **Cancel**. The browser returns to `/profile` with no change.

### Alternative path C: signed out

1. A signed-out visitor opens `/expenses/add` and is redirected to `/login`.
2. After signing in, the user lands on `/profile`. The form is not remembered.

## Edge Cases & Error Handling

| # | Scenario | Trigger | Expected behavior | Status | Shown to user |
| --- | --- | --- | --- | --- | --- |
| 1 | Form opened | `GET /expenses/add` | Form with today's date | 200 | Form |
| 2 | Empty amount | `amount=""` or whitespace | Nothing stored | 400 | "Amount is required." |
| 3 | Non-numeric amount | `abc`, `1e3`, `NaN`, `Infinity` | Nothing stored | 400 | "Please enter a valid amount." |
| 4 | Zero or negative | `0`, `-5` | Nothing stored | 400 | "Amount must be greater than zero." |
| 5 | Too many decimals | `12.345` | Nothing stored, no silent rounding | 400 | "Please enter a valid amount." |
| 6 | Amount over limit | `1000000.01` | Nothing stored | 400 | "Amount must be ₹10,00,000.00 or less." |
| 7 | Exact limit | `1000000` | Stored | 302 | Redirect to profile |
| 8 | Category missing or not in list | `category=""`, `category=Gifts`, a script tag | Nothing stored | 400 | "Please choose a category from the list." |
| 9 | Date missing | `date=""` | Nothing stored | 400 | "Date is required." |
| 10 | Date malformed or impossible | `05/03/2026`, `2026-02-30` | Nothing stored | 400 | "Please enter a valid date." |
| 11 | Future date | Tomorrow's date | Nothing stored | 400 | "Date cannot be in the future." |
| 12 | Today's date | `date` equals `date.today()` | Stored | 302 | Redirect to profile |
| 13 | Description blank | Only spaces | Stored with `description` NULL | 302 | Redirect to profile |
| 14 | Description too long | 201 characters | Nothing stored | 400 | "Description must be 200 characters or fewer." |
| 15 | Description exactly 200 | 200 characters | Stored | 302 | Redirect to profile |
| 16 | Extra form fields | `user_id=2`, `id=9` | Ignored. Row belongs to the session user. | 302 | Redirect to profile |
| 17 | Signed out | No session | Redirect to login | 302 | Login form |
| 18 | Missing user record | Session user not in `users` | Session cleared, redirect to login | 302 | Login form |
| 19 | Unsupported method | `PUT`, `DELETE` | Not allowed | 405 | Error page |
| 20 | Markup or SQL in text | `description="<b>x</b>"`, `'); DROP TABLE expenses; --` | Stored as plain text. Rendered escaped. | 302 | Text shown literally on profile |
| 21 | Database error | SQLite raises an error on insert | Not caught, as elsewhere in the app | 500 | Flask default page |
| 22 | Double submit | Form posted twice | Two rows. Not prevented in this step. | 302 | Redirect to profile |

## Validation & Business Rules

Server checks run in this order, and only the first failure is reported:

| Order | Rule | Message | Enforced |
| --- | --- | --- | --- |
| 1 | Amount present after trimming | "Amount is required." | Server; client via `required` |
| 2 | Amount is a finite decimal with at most 2 places | "Please enter a valid amount." | Server; client via `step="0.01"` |
| 3 | Amount greater than 0 | "Amount must be greater than zero." | Server; client via `min="0.01"` |
| 4 | Amount at most 1000000.00 | "Amount must be ₹10,00,000.00 or less." | Server |
| 5 | Category is one of `CATEGORIES` | "Please choose a category from the list." | Server; client via `<select>` |
| 6 | Date present | "Date is required." | Server; client via `required` |
| 7 | Date is `YYYY-MM-DD` and a real calendar date | "Please enter a valid date." | Server; client via `type="date"` |
| 8 | Date is not after today (`date.today()`) | "Date cannot be in the future." | Server; client via `max` attribute set to today |
| 9 | Description at most 200 characters after trimming | "Description must be 200 characters or fewer." | Server; client via `maxlength` |

Other rules:

- Amounts are stored as `REAL`. Values are limited to two decimals, so display stays exact in practice.
- Category names are stored exactly as in `CATEGORIES`, so the existing category totals group them correctly.
- An empty description is stored as `NULL`, not `''`.
- The client `max` attribute on the date input is set in the template to `date.today().isoformat()`.

## Acceptance Criteria

- [ ] The profile page shows an **Add expense** link inside the profile card, below the stats, and clicking it opens `/expenses/add`.
- [ ] `GET /expenses/add` returns `200` for a signed-in user and shows the four fields in the order in FR-4.
- [ ] The date field is pre-filled with today's date, and its `max` is today's date.
- [ ] A valid submission inserts exactly one row with the session user's id, returns `302` to `/profile` and shows the new expense in the all-time totals.
- [ ] Each validation rule in the table above returns `400` with its exact message, keeps the submitted values and writes no row.
- [ ] A blank description is stored as `NULL`.
- [ ] A `user_id` or `id` posted in the form is ignored.
- [ ] A signed-out request to `/expenses/add`, with GET or POST, redirects to `/login`.
- [ ] `PUT` and `DELETE` to `/expenses/add` return `405`.
- [ ] Markup and SQL strings in the description are stored and shown as plain text.
- [ ] `/expenses/edit/<id>` and `/expenses/<id>/delete` still return their placeholder text.
- [ ] At 360px wide the form fits without horizontal page scrolling.
- [ ] The form works with JavaScript disabled and with the keyboard alone, with visible focus.
- [ ] All existing tests pass without modification.

## Testing Requirements

Add `tests/test_add_expense.py`. Use the `tmp_db` and `app` fixtures from `tests/conftest.py` and the pytest-flask `client` fixture. Do not import `app` at module level. Follow the `app_mod`, `user_a`, `user_b`, `add_expense` and `sign_in` patterns in `tests/test_profile.py`. The test module's own helper for reading expense rows should query through `db.get_db()`.

### Unit tests

- `validate_expense`: a valid input returns `(Decimal("250.00"), None)`. Each row in the validation table returns its exact message. Boundary cases: `0.01` is valid, `1000000.00` is valid, `1000000.01` is invalid, `12.345` is invalid, `NaN` and `Infinity` are invalid.
- `create_expense`: inserts one row, returns its id, stores `NULL` when description is `None`, and keeps the user id it is given.

### Integration / route tests

- `GET /expenses/add` signed in: `200`, four fields in order, date pre-filled with `date.today().isoformat()`.
- `POST` valid form: `302` to `/profile`, one row in `expenses` for `user_a`, and the row's values match the form.
- `POST` each validation error: `400`, exact message, form values kept, and row count unchanged.
- `POST` with `user_id=2` in the form: the stored row belongs to the session user.
- Signed out `GET` and `POST`: `302` to `/login`, no row written.
- Session user missing from `users`: session cleared, `302` to `/login`.
- `PUT` and `DELETE`: `405`.
- Description with `<b>` and a SQL string: stored as typed, and the profile page shows it escaped.
- Profile page: after a valid POST, `/profile` shows the new expense in the stats and in "Recent expenses". The "Add expense" link is present.

### Manual checks

1. Sign in as `demo@spendly.com` / `demo123`, open **Add expense**, submit a valid expense and check the profile.
2. Submit with each invalid value and check the message and kept values.
3. Repeat at 360px and 900px wide, by keyboard only, and with JavaScript disabled.

Run the new file with `venv/bin/python -m pytest tests/test_add_expense.py -q`, then the full suite with `venv/bin/python -m pytest -q`.

## Dependencies & Considerations

- **Depends on:** `expenses` table and `get_db()` (`database/db.py`), `login_required` and `parse_iso_date` (`app.py`), the profile page (`.claude/specs/profile-page-designs.md`) and the date filter (`.claude/specs/date-filter-on-profile-page.md`).
- **Could break:** `tests/test_profile.py` counts "No expenses yet." on an empty account. Adding the **Add expense** link must not add that text. The link text is "Add expense", which does not match that check. The date filter spec also asks that the `Period:` line not contain "Total spent", "Expenses" or "Top category". The link must not contain those words.
- **New packages:** none. `decimal` is in the standard library.
- **Migration and compatibility:** none. The route's old placeholder text is replaced, and no other route depends on it.
- **Performance:** one insert per submission. No new index needed.
- **Privacy and logging:** amounts and descriptions are personal data. The route must not log them. No logging is added.
- **Trade-off:** no CSRF token and no double-submit protection in this step. Both need a package or extra code and are better handled in a separate change.

## Open Questions

1. **Future dates:** this spec rejects dates after today, which the date filter spec allows for browsing. Confirm that expenses should not be recorded in advance.
2. **Amount limit:** this spec uses ₹10,00,000.00 as the maximum. Confirm or change the limit.
3. **CSRF protection:** the app has no CSRF protection, and this spec does not add any. Confirm whether that should be handled in this step or separately.
4. **Category list:** the list matches the categories in the seed data. Confirm whether users should be able to add their own categories later.
