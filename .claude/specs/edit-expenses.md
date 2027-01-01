# Feature Spec: Editing Expenses

## Feature Overview

A signed-in user can correct an expense they have already recorded. Each row in the profile page's "Recent expenses" table gets an **Edit** link. The link opens a form at `/expenses/<id>/edit`, pre-filled with the saved values. Saving the form updates that one row and returns the user to `/profile`, where the totals and the recent list show the corrected values.

This is roadmap Step 8 ("Edit expense", `app.py`). It replaces the placeholder route `edit_expense(id)`, which currently returns the text `"Edit expense — coming in Step 8"` without checking who is signed in. Deleting expenses (Step 9) is out of scope.

The feature depends on the add-expense feature, which is already merged into `main`. It reuses that feature's validation (`validate_expense`), its categories (`CATEGORIES`) and its form layout. Only users who are signed in can edit, and a user can edit only the expenses that belong to them. The feature changes no schema.

## Problem Statement

The add-expense feature lets a user record an expense, but there is no way to fix one. A mistyped amount, a wrong category or a wrong date stays in the totals until the user finds a way to delete it, and delete is not built yet (Step 9). Today `edit_expense(id)` in `app.py` returns placeholder text, has no `@login_required`, accepts no methods other than `GET`, and never reads the `expenses` table. The profile template (`templates/profile.html`) has no link to edit anything. The "Recent expenses" table shows the date, category, description and amount, but no actions column.

The table `expenses` already has every column an edit needs: `id`, `user_id`, `amount`, `category`, `date` and `description`. `get_recent_expenses()` in `database/db.py` already selects `id`, but `profile()` in `app.py` does not pass it to the template. No schema change is needed. Ownership, the bug most likely to appear here, does not exist yet: nothing in the app checks that a row belongs to the signed-in user.

## Goals & Expected Outcomes

- **A user can correct any one of their expenses.** A valid submission changes exactly one row, the one with the given id and the session user's id.
- **Other users' expenses cannot be read or changed.** A request for another user's expense id returns `404` and shows nothing about that row.
- **The profile reflects the change.** After saving, the totals, the category breakdown and the "Recent expenses" table show the corrected values.
- **Invalid input is explained, not stored.** Every validation failure returns `400`, shows one specific message, keeps what the user typed, and changes nothing.
- **Editing is reachable from the profile page.** Every row in "Recent expenses" has an **Edit** link, so the user never has to type a URL.
- **Existing behavior is preserved.** Adding expenses, `/profile` filtering, login and registration behave as before, apart from the changes listed in this spec.

## Functional Requirements

### Entry point

- **FR-1:** Each row of the "Recent expenses" table on the profile page must show an **Edit** link in a new last column, labelled "Actions" in the header. The link goes to `url_for('edit_expense', id=e.id)`, which is `/expenses/<id>/edit`.
- **FR-2:** The **Edit** link must be a plain `<a>` with the text `Edit` and `aria-label="Edit expense on {{ e.date }}"`, so it works without JavaScript.
- **FR-3:** `profile()` in `app.py` must pass each row's `id` into the `recent` list, as `"id": row["id"]`. No other key in that list changes.

### Showing the form

- **FR-4:** `GET /expenses/<id>/edit` must render `templates/edit_expense.html` with status `200` when the signed-in user owns the expense with that id.
- **FR-5:** The form must have the same four fields, in the same order, with the same attributes and the same labels as the add-expense form (`templates/add_expense.html`):
  1. **Amount** (`name="amount"`, `type="number"`, `inputmode="decimal"`, `step="0.01"`, `min="0.01"`, required). It is the first field and uses the largest type size on the form.
  2. **Category** (`name="category"`, a `<select>`, required). Options are the values of `CATEGORIES` in order. No placeholder option is selected, because every saved expense has a category. The option whose value equals the saved category has `selected`.
  3. **Date** (`name="date"`, `type="date"`, required, `max` equal to today's ISO date).
  4. **Description** (`name="description"`, `type="text"`, optional, `maxlength="200"`).
- **FR-6:** The form is pre-filled with the saved values. `amount` is shown with two decimals: a stored `12.5` is shown as `12.50`. `description` is shown as an empty string when the stored value is `NULL`.
- **FR-7:** The page heading must be `<h1 class="auth-title">Edit expense</h1>` with the subtitle "Change the details of this expense". The submit button is labelled **Save changes** (class `btn-submit`). A **Cancel** link goes back to `/profile`.
- **FR-8:** Every field must have a visible `<label>` linked by `for`/`id`.
- **FR-9:** The form must post to `url_for('edit_expense', id=expense.id)`, so the id stays in the URL on a `400` re-render.

### Saving the change

- **FR-10:** `POST /expenses/<id>/edit` must read `amount`, `category`, `date` and `description` from `request.form` only, trim each value with `.strip()` and validate it with `validate_expense(...)`, exactly as `add_expense()` does. No other form field may be read or stored.
- **FR-11:** On success the route must run one `UPDATE` through a new helper `update_expense(user_id, expense_id, amount, category, date, description)` in `database/db.py`. The `WHERE` clause must contain both `id = ?` and `user_id = ?`. `description` is stored as `NULL` when it is empty after trimming. `amount` is stored as `float(value)`.
- **FR-12:** On success the route returns `302` to `/profile`. The update and the redirect happen only after validation has passed.
- **FR-13:** On a validation failure the route must re-render `edit_expense.html` with status `400`. The form must keep the submitted `amount`, `category`, `date` and `description`, and show the first error message above the form. Nothing is written to the database.
- **FR-14:** If `update_expense` reports that no row was changed (the expense was deleted or moved after the lookup), the route must return `404`.

### Access and ownership

- **FR-15:** `/expenses/<id>/edit` must use `@login_required` and `methods=["GET", "POST"]`. A signed-out request redirects to `/login` with `302`. Other methods return `405`.
- **FR-16:** A missing user record (session id not in `users`) must clear the session and redirect to `/login`, as `add_expense()` and `profile()` do. This check runs before the expense lookup.
- **FR-17:** The expense is looked up with a new helper `get_expense_for_user(user_id, expense_id)` in `database/db.py`, which returns the row for `id = ? AND user_id = ?` or `None`. If it returns `None`, the route calls `abort(404)`. The same `404` is returned for an id that does not exist and for an id that belongs to another user, so the response does not reveal whether the id exists.
- **FR-18:** `user_id` always comes from `session["user_id"]`. Any `user_id` or `id` posted in the form is ignored.

### Unchanged behavior

- **FR-19:** `add_expense()`, `profile()` except FR-3, `login()`, `register()`, `landing()`, the terms and privacy routes and `/logout` must behave as before.
- **FR-20:** The `delete_expense(id)` placeholder route must stay as it is: it still returns `"Delete expense — coming in Step 9"`.

## Technical Requirements

### Components

| File | Change |
| --- | --- |
| `app.py` | Add `abort` to the `flask` import. Import `get_expense_for_user` and `update_expense` from `database.db`. Replace the `edit_expense(id)` placeholder with the route described below. Change `profile()` only to add `"id": row["id"]` to each `recent` dict (FR-3). `CATEGORIES`, `AMOUNT_MAX`, `DESCRIPTION_MAX` and `validate_expense` are reused unchanged. |
| `database/db.py` | **New helper** `get_expense_for_user(user_id, expense_id)`. **New helper** `update_expense(user_id, expense_id, amount, category, date, description)`. Both are added after `create_expense`. |
| `templates/edit_expense.html` | **New.** Extends `base.html`. Same structure as `add_expense.html` with the changes in FR-5 to FR-9. |
| `templates/profile.html` | Add the "Actions" column header and the **Edit** link cell to the "Recent expenses" table (FR-1, FR-2). |
| `static/css/style.css` | Add an "Edit expense" section before the existing `@media` rules. Add a `.recent-edit` link style and its `:focus-visible` rule, and make the link fit in the phone card layout of `.recent-table`. Use existing tokens only. |
| `tests/test_edit_expense.py` | **New.** Tests for this feature. |
| `tests/test_add_expense.py` | Update `test_edit_and_delete_placeholders_unchanged` so it checks only the delete placeholder. The edit route is no longer a placeholder, and its behavior is tested in `tests/test_edit_expense.py`. See Dependencies. |

No other files change. `static/js/main.js`, `requirements.txt`, `templates/base.html` and `templates/add_expense.html` stay as they are.

### Routes / APIs

| Method | Path | Request | Response |
| --- | --- | --- | --- |
| GET | `/expenses/<int:id>/edit` | none | `200` with the form pre-filled. `302` to `/login` if signed out or the user is missing. `404` if the expense does not exist or belongs to another user. |
| POST | `/expenses/<int:id>/edit` | Form fields `amount`, `category`, `date`, `description` | `302` to `/profile` on success. `400` with the form and one error message on validation failure. `404` if the expense does not exist, belongs to another user, or was removed before the update. `302` to `/login` if signed out or the user is missing. |
| other | `/expenses/<int:id>/edit` | n/a | `405` |

The route name stays `edit_expense`, so `url_for('edit_expense', id=...)` works. `<int:id>` already rejects non-numeric ids with Flask's `404`.

### Route code outline

```python
@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(id):
    user = get_user_by_id(session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    expense = get_expense_for_user(user["id"], id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template("edit_expense.html", expense_id=id,
                               today=date.today().isoformat(), categories=CATEGORIES,
                               form={"amount": f"{expense['amount']:.2f}",
                                     "category": expense["category"],
                                     "date": expense["date"],
                                     "description": expense["description"] or ""})

    form = {
        "amount": request.form.get("amount", "").strip(),
        "category": request.form.get("category", "").strip(),
        "date": request.form.get("date", "").strip(),
        "description": request.form.get("description", "").strip(),
    }
    value, error = validate_expense(form["amount"], form["category"],
                                    form["date"], form["description"])
    if error:
        return render_template("edit_expense.html", expense_id=id,
                               today=date.today().isoformat(), categories=CATEGORIES,
                               form=form, error=error), 400

    if not update_expense(user["id"], id, float(value), form["category"],
                          form["date"], form["description"] or None):
        abort(404)
    return redirect(url_for("profile"))
```

### Helpers (new, in `database/db.py`)

```python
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
```

### Validation

Reuse `validate_expense(amount, category, date_value, description)` from `app.py` without changes. The rules are listed under Validation & Business Rules below. The function returns only the first error, in the order listed there.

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
created_at  TEXT DEFAULT (datetime('now'))   -- not changed by an edit
```

`created_at` is not changed by an edit. It records when the row was first added.

Existing index `idx_expenses_user_date ON expenses (user_id, date)` already covers the `user_id` filter. The lookup by `id` uses the primary key. No new index is needed.

### Services & integrations

No external services and no new packages.

Existing helpers reused unchanged: `login_required`, `get_user_by_id`, `validate_expense`, `CATEGORIES`, `format_date`, `format_currency`, `get_db`, `get_recent_expenses`. `create_expense` is not called by this feature.

### Template and styles

`templates/edit_expense.html` follows `add_expense.html`: `{% extends "base.html" %}`, a `<section class="auth-section">` with `.auth-container`, the `.auth-header` and `.auth-card` with the `<div class="auth-error" role="alert">` block shown only when `error` is set. The `<form>` has `class="expense-form"`, `method="POST"` and `action="{{ url_for('edit_expense', id=expense_id) }}"`. The amount field keeps the `expense-amount` class, and the optional-field marker keeps the `expense-optional` class.

Style rules:

- Use existing tokens only (`--ink`, `--ink-muted`, `--accent`, `--paper-card`, `--border`, `--radius-*`, `--font-display`, `--font-body`, `--danger`). No inline `style=` attributes and no new colours.
- `.recent-edit` (the profile link) is a small text link: `color: var(--accent)`, `font-weight: 500`, no underline by default, underline on hover. It must be at least 44px tall on phones by using `padding` on the link, so the tap target is usable.
- In the `.recent-table` card layout at 600px and below, the **Edit** link sits at the end of the card's row, aligned to the right. It must not push the page wider than the viewport at 360px.
- Focus: the link, the form inputs, the select, the submit button and the cancel link get `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }`.
- At 600px and below the form stays single-column, and the page must not scroll horizontally at 360px.

### Security

- **SQL injection:** every value reaches SQL only through `?` placeholders in `get_expense_for_user` and `update_expense`.
- **Ownership:** every read and write is filtered by `user_id = ?` with the session user's id. The id in the URL alone never selects a row.
- **Information leak:** a row that exists but belongs to another user returns the same `404` as a row that does not exist.
- **Escaping:** values the user typed are re-rendered inside quoted attributes and text. Rely on Jinja2 autoescaping. Do not use `|safe`.
- **Input bounds:** amount range, category whitelist, date format, and description length are enforced on the server by `validate_expense`.
- **CSRF:** the app has no CSRF protection, and this spec adds none (see Open Questions). The POST changes data, so the gap applies to it.
- **Sessions and passwords:** no change.
- **Logging:** the route must not log the amount, category, date or description.

## User Flow

### Main path: correct an expense

1. The user signs in and lands on `/profile`. The "Recent expenses" table shows the newest 10 expenses, each with an **Edit** link.
2. The user clicks **Edit** on the row for a lunch recorded at `45.00` in the category `Food`. The browser requests `/expenses/12/edit`.
3. The form shows with the saved values: amount `45.00`, category **Food** selected, the saved date and the saved description.
4. The user changes the amount to `52.50` and clicks **Save changes**. The browser posts the form.
5. The server validates the values, runs `UPDATE` for expense 12 and this user, and returns `302` to `/profile`.
6. The profile reloads. The totals, the category breakdown and the "Recent expenses" row show `₹52.50`.

### Alternative path A: invalid input

1. The user clears the amount and clicks **Save changes**. The browser blocks the submit because the field is `required`. If client checks are bypassed, the server returns `400` with "Amount is required."
2. The server returns `400`. The form keeps the values the user submitted and shows one message above it. The row is unchanged.

### Alternative path B: cancel

1. The user clicks **Cancel** (or "Cancel and go back to your profile"). The browser returns to `/profile`. Nothing is changed.

### Alternative path C: someone else's or a missing expense

1. A signed-in user opens `/expenses/<id>/edit` for an id that belongs to another user, or that does not exist. The server returns `404`. The page does not show the expense, and nothing is changed.

### Alternative path D: signed out

1. A signed-out visitor opens `/expenses/<id>/edit` and is redirected to `/login`.
2. After signing in, the user lands on `/profile`. The edit is not remembered.

### Alternative path E: expense removed while the form is open

1. The user opens the form for expense 12. Expense 12 is removed from another browser session (delete is not built yet, so this happens only through the database).
2. The user submits. `update_expense` changes no row, and the server returns `404`.

## Edge Cases & Error Handling

| # | Scenario | Trigger | Expected behavior | Status | Shown to user |
| --- | --- | --- | --- | --- | --- |
| 1 | Form opened for own expense | `GET /expenses/<id>/edit` | Form pre-filled with saved values | 200 | Form |
| 2 | Amount stored with one decimal | Stored `12.5` | Input shows `12.50` | 200 | Form |
| 3 | Description stored as NULL | Stored `NULL` | Input is empty | 200 | Form |
| 4 | Empty amount | `amount=""` or spaces | Row unchanged | 400 | "Amount is required." |
| 5 | Non-numeric amount | `abc`, `1e3`, `NaN`, `Infinity` | Row unchanged | 400 | "Please enter a valid amount." |
| 6 | Zero or negative | `0`, `-5` | Row unchanged | 400 | "Amount must be greater than zero." |
| 7 | Too many decimals | `12.345` | Row unchanged, no silent rounding | 400 | "Please enter a valid amount." |
| 8 | Amount over limit | `1000000.01` | Row unchanged | 400 | "Amount must be ₹10,00,000.00 or less." |
| 9 | Exact limit | `1000000` | Updated | 302 | Redirect to profile |
| 10 | Category missing or not in list | `category=""`, `category=Gifts`, a script tag | Row unchanged | 400 | "Please choose a category from the list." |
| 11 | Date missing | `date=""` | Row unchanged | 400 | "Date is required." |
| 12 | Date malformed or impossible | `05/03/2026`, `2026-02-30` | Row unchanged | 400 | "Please enter a valid date." |
| 13 | Future date | Tomorrow's date | Row unchanged | 400 | "Date cannot be in the future." |
| 14 | Description cleared | Only spaces | Updated with `description` NULL | 302 | Redirect to profile |
| 15 | Description too long | 201 characters | Row unchanged | 400 | "Description must be 200 characters or fewer." |
| 16 | Description exactly 200 | 200 characters | Updated | 302 | Redirect to profile |
| 17 | Extra form fields | `user_id=2`, `id=9` | Ignored. Only the session user's row with the URL id changes. | 302 | Redirect to profile |
| 18 | Another user's expense | GET or POST for a row owned by someone else | Nothing read or changed | 404 | Flask default "Not Found" page |
| 19 | Unknown expense id | GET or POST for an id not in `expenses` | Nothing changed | 404 | Flask default "Not Found" page |
| 20 | Non-numeric id | `/expenses/abc/edit` | Route does not match | 404 | Flask default "Not Found" page |
| 21 | Expense removed before save | Row deleted between lookup and `UPDATE` | `update_expense` returns False | 404 | Flask default "Not Found" page |
| 22 | Signed out | No session, GET or POST | Redirect to login | 302 | Login form |
| 23 | Missing user record | Session user not in `users` | Session cleared, redirect to login | 302 | Login form |
| 24 | Unsupported method | `PUT`, `DELETE` | Not allowed | 405 | Error page |
| 25 | Markup or SQL in text | `description="<b>x</b>"`, `'); DROP TABLE expenses; --` | Stored as plain text. Rendered escaped. | 302 | Text shown literally on profile |
| 26 | Database error | SQLite raises during `UPDATE` | Not caught, as elsewhere in the app | 500 | Flask default page |
| 27 | Double submit | Form posted twice with the same values | Same row, same values. Idempotent. | 302 | Redirect to profile |

## Validation & Business Rules

Server checks run in the order of `validate_expense`, and only the first failure is reported. They are the same checks as for adding an expense:

| Order | Rule | Message | Enforced |
| --- | --- | --- | --- |
| 1 | Amount present after trimming | "Amount is required." | Server; client via `required` |
| 2 | Amount is a finite decimal with at most 2 places | "Please enter a valid amount." | Server (`AMOUNT_RE`); client via `step="0.01"` |
| 3 | Amount greater than 0 | "Amount must be greater than zero." | Server; client via `min="0.01"` |
| 4 | Amount at most 1000000.00 | "Amount must be ₹10,00,000.00 or less." | Server |
| 5 | Category is one of `CATEGORIES` | "Please choose a category from the list." | Server; client via `<select>` |
| 6 | Date present | "Date is required." | Server; client via `required` |
| 7 | Date is `YYYY-MM-DD` and a real calendar date | "Please enter a valid date." | Server (`parse_iso_date`); client via `type="date"` |
| 8 | Date is not after today (`date.today()`) | "Date cannot be in the future." | Server; client via `max` |
| 9 | Description at most 200 characters after trimming | "Description must be 200 characters or fewer." | Server; client via `maxlength` |

Other rules:

- Ownership is checked on every GET and POST before any other work, by the `user_id` in the `WHERE` clause (FR-17).
- An edit changes only `amount`, `category`, `date` and `description`. It never changes `id`, `user_id` or `created_at`.
- An empty description is stored as `NULL`, not `''`.
- Saved categories that are no longer in `CATEGORIES` cannot be selected in the form. Such a row fails validation on save until its category is changed to one in the list. Seed data uses only listed categories, so this affects only rows written outside the app.
- Editing a date changes which period the row appears in on the profile filter. This is expected.

## Acceptance Criteria

- [ ] Each row of "Recent expenses" on `/profile` has an **Edit** link in an "Actions" column, and clicking it opens `/expenses/<id>/edit` for that row.
- [ ] `GET /expenses/<id>/edit` returns `200` for the owner. The four fields are in the order in FR-5, and the values match the saved row.
- [ ] The amount field shows two decimals, and the category option matching the saved value is selected.
- [ ] A valid submission changes exactly one row, the one with that id, and returns `302` to `/profile`. The profile shows the new values in the totals and in "Recent expenses".
- [ ] Each validation rule in the table above returns `400` with its exact message, keeps the submitted values and leaves the row unchanged.
- [ ] A cleared description is stored as `NULL`.
- [ ] `GET` and `POST` to another user's expense id return `404`, and the row is unchanged.
- [ ] `GET` and `POST` to an unknown id return `404`.
- [ ] A `user_id` or `id` posted in the form is ignored.
- [ ] A signed-out request to `/expenses/<id>/edit`, with GET or POST, redirects to `/login`.
- [ ] `PUT` and `DELETE` to `/expenses/<id>/edit` return `405`.
- [ ] Markup and SQL strings in the description are stored and shown as plain text.
- [ ] `/expenses/<id>/delete` still returns `"Delete expense — coming in Step 9"`.
- [ ] Adding an expense from `/expenses/add` still works as before.
- [ ] At 360px wide the edit form fits without horizontal page scrolling, and the **Edit** link fits inside its table card.
- [ ] The edit form and the **Edit** link work with JavaScript disabled and with the keyboard alone, with visible focus.
- [ ] `venv/bin/python -m pytest -q` passes, with only the test change listed under Components.

## Testing Requirements

Add `tests/test_edit_expense.py`. Use the `tmp_db` and `app` fixtures from `tests/conftest.py` and the pytest-flask `client` fixture. Do not import `app` at module level. Follow the `app_mod`, `user_a`, `user_b`, `sign_in` and `valid_form` patterns in `tests/test_add_expense.py`. The test module's helper for reading rows queries through `db.get_db()`. Create a seeded expense for `user_a` and one for `user_b` in the fixtures, using `db.create_expense(...)`.

Update `tests/test_add_expense.py`: change `test_edit_and_delete_placeholders_unchanged` so that it checks only `/expenses/1/delete`, which still returns `"Delete expense — coming in Step 9"`. Remove the edit half of that test, since the edit route is now covered in `tests/test_edit_expense.py`.

### Unit tests

- `get_expense_for_user(user_a_id, expense_id)` returns the row for the owner, and `None` for `user_b`'s expense id and for an unknown id.
- `update_expense` returns `True` and changes one row when the id and user match. It returns `False` and changes nothing when the user id does not match or the id does not exist.
- `update_expense` stores `None` for `description` and keeps the other columns of the same row unchanged.
- `validate_expense` is already covered by `tests/test_add_expense.py`. Add no new validation tests, but assert in the route tests that the same messages appear.

### Integration / route tests

- `GET /expenses/<id>/edit` signed in as the owner: `200`, four fields in order, values pre-filled, amount `12.5` shown as `12.50`.
- `GET` with a `NULL` description: the description input's `value` is empty.
- `POST` valid form: `302` to `/profile`, the row has the new values, and `created_at` is unchanged.
- `POST` each validation error from the table: `400`, the exact message, the submitted values are kept, and the row is unchanged.
- `POST` with `description="   "`: `302`, the stored description is `NULL`.
- `GET` and `POST` to `user_b`'s expense while signed in as `user_a`: `404`, and `user_b`'s row is unchanged.
- `GET` and `POST` to an unknown id: `404`.
- `POST` with `user_id=2` and `id=<other>` in the form: only the URL row changes, and its `user_id` is the session user's.
- Signed out `GET` and `POST`: `302` to `/login`, no row changed.
- Session user missing from `users`: session cleared, `302` to `/login`.
- `PUT` and `DELETE`: `405`.
- Description with `<b>` and a SQL string: stored as typed, and the edit form shows the text escaped (`&lt;b&gt;`).
- Profile page: every recent row contains an `href` to `/expenses/<id>/edit` for its own id. After a valid POST, `/profile` shows the new amount in the stats and in "Recent expenses".
- The profile stats text does not change: the word "Edit" does not appear in the stat labels.

### Manual checks

1. Sign in as `demo@spendly.com` / `demo123`. On `/profile`, click **Edit** on a seeded row, change the amount, save, and check the totals and the row.
2. Submit each invalid value and check the message, the kept values and that the row is unchanged.
3. Open an edit URL for an id that does not exist, and check the `404` page.
4. Repeat at 360px and 900px wide, by keyboard only, and with JavaScript disabled.

Run the new file with `venv/bin/python -m pytest tests/test_edit_expense.py -q`, then the full suite with `venv/bin/python -m pytest -q`.

## Dependencies & Considerations

- **Depends on:** the add-expense feature (`app.py` `add_expense()` and `validate_expense`, `templates/add_expense.html`, `.claude/specs/adding-new-expenses-on-profilepage.md`), the `expenses` table and `get_db()` (`database/db.py`), `login_required` and `get_user_by_id` (`app.py`), and the profile page (`.claude/specs/profile-page-designs.md`).
- **Could break:**
  - `tests/test_add_expense.py::test_edit_and_delete_placeholders_unchanged` asserts the old edit placeholder text. It must be updated as described under Testing Requirements. This is the one existing test that changes. The add-expense spec's FR-16 said the edit placeholder "must stay as it is". This feature supersedes that rule for the edit route only.
  - `tests/test_profile.py` and `tests/test_profile_date_filter.py` check profile text such as "No expenses yet.", "Total spent", "Expenses", "Top category" and the `Period:` line. Adding the "Actions" header and the **Edit** links must not add any of these strings. The link text "Edit" and the header "Actions" do not match those checks.
  - The "Recent expenses" table gets a fifth column. Any test that counts `td` cells in that table must be checked.
  - The phone card layout of `.recent-table` in `static/css/style.css` (around lines 1113–1129) hides the table header and stacks each row. The new column must fit that layout.
- **New packages:** none.
- **Migration and compatibility:** none. Existing rows keep their ids, so existing links and bookmarks keep working.
- **Performance:** one extra `SELECT` and one `UPDATE` per request, both by primary key and `user_id`. No new index.
- **Privacy and logging:** the route must not log amounts, categories, dates or descriptions. Edit errors are shown only to the signed-in owner.
- **Trade-offs:**
  - Form markup is duplicated between `add_expense.html` and `edit_expense.html`. Extracting a shared partial would touch the add page, which is already shipped. Duplication keeps this change contained. A shared partial can be done later as a cleanup.
  - Only the 10 newest expenses have an **Edit** link on the profile. Older expenses are reachable only by URL until a full expense list exists. See Open Questions.
  - No CSRF token and no double-submit protection, as in the add-expense feature.

## Open Questions

1. **Redirect after save:** this spec returns to `/profile` with no date filter. If the user was viewing "This month" or a custom range, should the save return to that filtered view? Confirm the behavior. Keeping the filter would need the filter query string passed through the form.
2. **Editing older expenses:** only the 10 newest rows on the profile have an **Edit** link. Should the profile get a full expense list or a "Show all" view so older expenses can be edited from the page? This spec does not add one.
3. **Not-found response:** this spec uses Flask's default `404` page for another user's expense and for an unknown id, so the two cannot be told apart. Confirm that the app should not get a custom `404` template in this step.
4. **Future dates:** as in the add-expense feature, this spec rejects dates after today. Confirm this also applies to edits.
5. **CSRF protection:** the app has no CSRF protection, and this spec does not add any. Confirm whether that should be handled in this step or separately, as for adding expenses.
