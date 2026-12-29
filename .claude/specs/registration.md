# Feature Spec: User Registration

## Feature Overview

User registration lets a new visitor create a Spendly account by submitting their full name, email address, and password on the existing `/register` page. On success, the account is stored in the `users` table with a hashed password, and the visitor is sent to the sign-in page so they can log in.

Registration is the first step that turns the app from a set of static pages into a multi-user application. Every later feature (login, profile, expenses) depends on users existing in the database. Users are typically individuals tracking their own personal expenses, so the feature must keep each account's credentials and data private.

The `/register` route and its template already exist and render the form. What is missing is handling the `POST` submission: validating input, creating the user, and showing errors.

## Problem Statement

Today, `GET /register` renders the form in `templates/register.html`, but submitting it posts to `/register` and the route only accepts `GET` (`app.py:21-23`). Flask returns `405 Method Not Allowed`, so no one can create an account. The `users` table is only populated with the single demo user inserted by `seed_db()` (`database/db.py:48-86`).

Without registration, the app cannot support real users, and the login, profile, and expense features cannot be tested with new accounts.

## Goals & Expected Outcomes

- **Accounts can be created from the UI.** A visitor who fills in the form with valid data gets a row in `users` and is redirected to `/login`.
- **Passwords are never stored in plain text.** Every new row's `password_hash` is a `pbkdf2:sha256` hash that verifies against the submitted password.
- **Invalid input is rejected with a clear message.** The form re-renders with the error and keeps the non-sensitive values the user already typed.
- **Duplicate emails are rejected.** Email addresses are unique regardless of letter case or surrounding spaces.
- **Existing behavior is unchanged.** The landing, login, terms, and privacy pages, the demo seed, and all placeholder routes keep working.

## Functional Requirements

- **FR-1:** `/register` must accept both `GET` and `POST`. `GET` renders the form as it does today.
- **FR-2:** On `POST`, the server reads `name`, `email`, and `password` from the form body. Missing keys are treated as empty strings.
- **FR-3:** `name` is trimmed of leading and trailing whitespace before validation and storage. Internal spaces are kept.
- **FR-4:** `email` is trimmed and converted to lowercase before validation and storage.
- **FR-5:** `password` is not trimmed. It is used exactly as submitted.
- **FR-6:** If any validation rule in the "Validation & Business Rules" section fails, no row is inserted. The response re-renders `register.html` with HTTP status `400`, an `error` message naming the first failing rule, and the `name` and `email` values pre-filled. The password field is never pre-filled.
- **FR-7:** If the email already exists in `users`, no row is inserted. The response re-renders the form with HTTP status `409` and the error "An account with this email already exists."
- **FR-8:** If validation passes and the email is free, the server inserts one row into `users` with `name`, the normalized `email`, and `password_hash = generate_password_hash(password, method="pbkdf2:sha256")`. `created_at` is left to the database default.
- **FR-9:** After a successful insert, the response is an HTTP `302` redirect to `/login`. No session is created by this feature.
- **FR-10:** The `error` variable is rendered in the existing `.auth-error` block of `register.html`. No new UI pattern is introduced.
- **FR-11:** The database helper functions live in `database/db.py`. The route in `app.py` must not write raw SQL.

## Technical Requirements

### Components

| File | Change |
| --- | --- |
| `app.py` | Change the `/register` route to accept `GET` and `POST`. Import the new helpers from `database.db`. Keep all other routes unchanged. |
| `database/db.py` | Add `get_user_by_email(email)` and `create_user(name, email, password_hash)`. Do not change `get_db()`, `init_db()`, or `seed_db()`. |
| `templates/register.html` | Add `value="{{ name or '' }}"` to the name input and `value="{{ email or '' }}"` to the email input. Do not add a value to the password input. Optionally add `minlength="8"` to the password input. |
| `tests/conftest.py` (new) | Pytest fixtures that point `database.db.DB_PATH` at a temporary SQLite file and create the app test client. |
| `tests/test_registration.py` (new) | Route and helper tests described in "Testing Requirements". |

No other files change. `static/`, the other templates, and the schema stay as they are.

### Routes / APIs

| Method | Path | Request body | Success response | Error responses |
| --- | --- | --- | --- | --- |
| GET | `/register` | none | `200`, renders `register.html` | none |
| POST | `/register` | form fields `name`, `email`, `password` (`application/x-www-form-urlencoded`) | `302` to `/login` | `400` validation failure, re-renders form. `409` duplicate email, re-renders form. |

The form in `register.html` already uses `method="POST" action="/register"`, so no change to the form action is needed.

### Helper functions (`database/db.py`)

```python
def get_user_by_email(email):
    """Return the users row whose email matches exactly, or None.
    Expects an already-normalized (trimmed, lowercase) email."""

def create_user(name, email, password_hash):
    """Insert one user and return its new id.
    Raises sqlite3.IntegrityError if the email already exists."""
```

Both functions:
- Open a connection with `get_db()` and close it in a `finally` block, as the existing functions do.
- Use parameterized queries only (`?` placeholders).
- Commit after the insert in `create_user`.

### Route logic (`app.py`)

Pseudocode for the `POST` branch:

```python
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    error = validate_registration(name, email, password)   # returns str or None
    if error:
        return render_template("register.html", error=error, name=name, email=email), 400

    if get_user_by_email(email):
        return render_template("register.html", error="An account with this email already exists.",
                               name=name, email=email), 409

    try:
        create_user(name, email, generate_password_hash(password, method="pbkdf2:sha256"))
    except sqlite3.IntegrityError:
        # Another request registered the same email between the check and the insert.
        return render_template("register.html", error="An account with this email already exists.",
                               name=name, email=email), 409

    return redirect(url_for("login"))
```

`validate_registration(name, email, password)` is a plain function in `app.py` (or a small `validators` section there). It returns the first error message found, checking rules in the order listed in the next section, or `None` if all pass.

Imports needed in `app.py`: `request`, `redirect`, `url_for` from `flask`; `sqlite3`; `generate_password_hash` from `werkzeug.security`; and the helpers from `database.db`.

### Data models

No schema change. The existing `users` table is used as defined in `database/db.py:24-30`:

```sql
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    TEXT DEFAULT (datetime('now'))
);
```

The `UNIQUE` constraint on `email` is the final guard against duplicates. The explicit lookup in the route gives a clean error message, and the `IntegrityError` catch handles the race case.

**Existing data:** the demo user `demo@spendly.com` is already lowercase, so the normalization rule does not affect it. No migration is needed.

### Services & integrations

- **werkzeug.security**: `generate_password_hash` with `method="pbkdf2:sha256"`, the same method `seed_db()` uses (`database/db.py:60`). Do not use a different algorithm, or the seeded demo user and new users will be inconsistent.
- **sqlite3**: standard library, through `get_db()`.
- No new pip packages. `requirements.txt` stays unchanged.
- No email verification, no external service.

### Security

- **Password hashing:** `pbkdf2:sha256` via werkzeug, as above. Plain-text passwords must never reach the database, logs, or the response.
- **SQL injection:** every query uses `?` placeholders. No string formatting in SQL.
- **Template escaping:** Jinja2 auto-escapes `{{ name }}` and `{{ email }}`, so pre-filling values is safe. Do not use `|safe`.
- **Password echo:** the password is never returned to the template, even on error.
- **Logging:** do not log form values or passwords. Errors are returned to the user as messages, and unexpected exceptions go to Flask's default error handling.
- **CSRF:** the app has no CSRF protection today, and this feature does not add a CSRF dependency. Noted under "Dependencies & Considerations".
- **Account enumeration:** the `409` duplicate message reveals that an email is registered. See "Dependencies & Considerations" for the trade-off.

## User Flow

### Main path: successful registration

1. The user opens `/register` (linked from the navbar "Get started" button and from the "Create one free" link on the login page).
2. The page shows the form: Full name, Email address, Password.
3. The user types a name, a valid email, and a password of at least 8 characters.
4. The user clicks **Create account**. The browser sends `POST /register`.
5. The server validates the input, finds no existing account with that email, hashes the password, and inserts the row.
6. The browser is redirected to `/login` (`302`).
7. The sign-in page is shown. The user can now log in (login is a separate feature).

### Alternative path A: validation error

1. Steps 1-4 as above, but the input is invalid (for example, a password of 5 characters).
2. The server re-renders `/register` with the error shown in the `.auth-error` box above the form (`400`).
3. The name and email fields keep the values the user typed. The password field is empty.
4. The user corrects the input and resubmits.

### Alternative path B: email already registered

1. The user submits an email that is already in `users` (in any letter case).
2. The server re-renders the form with "An account with this email already exists." (`409`).
3. The user can switch to the sign-in page with the "Sign in" link, or use a different email.

### Alternative path C: browser-side validation

1. The browser's built-in checks (`required`, `type="email"`) run before the request is sent. The user sees the browser's own message and no request is made.
2. These checks are a convenience only. The server validates the same rules again (see FR-6 and "Validation & Business Rules").

### Alternative path D: user navigates away

Nothing is saved until the insert succeeds. Abandoning the form creates no partial data.

## Edge Cases & Error Handling

| # | Scenario | Trigger | Expected behavior | Status | Message shown |
| --- | --- | --- | --- | --- | --- |
| 1 | Empty name | `name` is empty or only spaces | Re-render form, no insert | 400 | "Full name is required." |
| 2 | Name too long | `name` is more than 100 characters after trimming | Re-render form, no insert | 400 | "Full name must be 100 characters or fewer." |
| 3 | Empty email | `email` is empty or only spaces | Re-render form, no insert | 400 | "Email address is required." |
| 4 | Malformed email | `email` does not match the format rule | Re-render form, no insert | 400 | "Please enter a valid email address." |
| 5 | Email too long | `email` is more than 254 characters | Re-render form, no insert | 400 | "Please enter a valid email address." |
| 6 | Empty password | `password` is empty | Re-render form, no insert | 400 | "Password is required." |
| 7 | Short password | `len(password) < 8` | Re-render form, no insert | 400 | "Password must be at least 8 characters." |
| 8 | Very long password | `len(password) > 128` | Re-render form, no insert | 400 | "Password must be 128 characters or fewer." |
| 9 | Duplicate email, same case | Email already exists exactly | Re-render form, no insert | 409 | "An account with this email already exists." |
| 10 | Duplicate email, different case or spaces | `" Priya@X.com "` when `priya@x.com` exists | Normalized first, then treated as #9 | 409 | Same as #9 |
| 11 | Race on duplicate email | Two requests with the same new email arrive together | The second insert raises `IntegrityError`, caught and treated as #9 | 409 | Same as #9 |
| 12 | Missing form field | Request omits `name`, `email`, or `password` | Treated as empty string, handled as #1, #3, or #6 | 400 | As above |
| 13 | Non-ASCII name | e.g. "Priyā Nair" or "சுந்தர்" | Accepted and stored as given (UTF-8) | 302 | none |
| 14 | Whitespace-only password | `"        "` (8 spaces) | Accepted: length is 8 and the password is not trimmed | 302 | none |
| 15 | Database unreachable or locked | SQLite error other than `IntegrityError` | Not caught by the route. Flask returns its default 500 page. The error is logged by Flask in debug mode. No partial row is written. | 500 | Flask default error page |
| 16 | GET with query string | `/register?foo=bar` | Ignored; form is rendered | 200 | none |
| 17 | Method not allowed | `PUT /register` | Flask default 405 | 405 | Flask default |
| 18 | Repeated submit (double click) | Same form submitted twice quickly | First request inserts; second gets #9 | 302 then 409 | As #9 |

## Validation & Business Rules

Rules are checked in the order listed. The first failure is reported.

| Field | Rule | Exact value | Enforced in |
| --- | --- | --- | --- |
| name | Required after trimming | length >= 1 | Server (`validate_registration`) |
| name | Maximum length | length <= 100 | Server |
| name | Any characters allowed | No pattern restriction, to allow international names | Server |
| email | Required after trimming and lowercasing | length >= 1 | Server |
| email | Maximum length | length <= 254 (RFC 5321 practical limit) | Server |
| email | Format | Regex `^[^@\s]+@[^@\s]+\.[^@\s]+$` (one `@`, no spaces, a dot in the domain) | Server |
| email | Uniqueness | No existing row with the same normalized email | Server (lookup) and database (`UNIQUE`) |
| password | Required | length >= 1 | Server |
| password | Minimum length | length >= 8 (matches the template placeholder "Min. 8 characters") | Server (and `minlength="8"` in the browser) |
| password | Maximum length | length <= 128 (limits hashing cost for oversized input) | Server |
| password | Complexity | None beyond length. Mixed case or digits are not required. | Not enforced |
| password | Trimming | None. Stored as submitted. | Server |
| account | Starting state | `created_at` set by database; no email verification; account is active immediately | Database default |

Notes:
- Email normalization is `strip()` then `lower()`. The address is stored in this form, so lookups are exact matches on the normalized value. This keeps the lookup simple and makes the `UNIQUE` constraint enforce case-insensitive uniqueness.
- The email regex is deliberately simple. Full RFC 5322 validation is not required.

## Acceptance Criteria

- [ ] `GET /register` returns `200` and the form, as before.
- [ ] `POST /register` with valid data returns `302` with `Location: /login`.
- [ ] After a successful POST, exactly one new row exists in `users` with the trimmed name and lowercase email.
- [ ] The stored `password_hash` starts with `pbkdf2:sha256:` and `werkzeug.security.check_password_hash(hash, submitted_password)` returns `True`.
- [ ] The plain-text password does not appear anywhere in the `users` table.
- [ ] A POST with an empty name returns `400`, shows "Full name is required.", and inserts no row.
- [ ] A POST with a malformed email returns `400`, shows "Please enter a valid email address.", and inserts no row.
- [ ] A POST with a password of 7 characters returns `400`, shows "Password must be at least 8 characters.", and inserts no row.
- [ ] After a validation error, the name and email fields are pre-filled and the password field is empty.
- [ ] Registering `demo@spendly.com` returns `409` and shows "An account with this email already exists.", and the demo user is unchanged.
- [ ] Registering `DEMO@spendly.com` (uppercase) returns `409` as well.
- [ ] Registering an email with surrounding spaces stores the trimmed, lowercase form.
- [ ] `seed_db()` still inserts the demo user and 8 expenses on an empty database, and still does nothing on a populated one.
- [ ] No SQL in `app.py` uses string formatting. All queries in the new helpers use `?` placeholders.
- [ ] `requirements.txt` is unchanged.
- [ ] `pytest` passes with the tests described below.

## Testing Requirements

Pytest and pytest-flask are already in `requirements.txt` but there is no test setup yet. The minimum to add:

### Setup (`tests/conftest.py`)

- A fixture `tmp_db` that sets `database.db.DB_PATH` to a file in pytest's `tmp_path`, runs `init_db()`, and yields the path. It must not touch the real `spendly.db`.
- A fixture `client` that returns `app.test_client()` with `app.config["TESTING"] = True`.

**Important:** `app.py` runs `init_db()` and `seed_db()` at import time against the real database. Tests must either avoid importing the real app before the fixture patches `DB_PATH`, or the startup code must be moved into a function that tests can control. See "Dependencies & Considerations".

### Unit tests: `database/db.py` helpers

| Test | Input | Expected |
| --- | --- | --- |
| `create_user` inserts a row | `("A", "a@x.com", "hash")` | Returns an integer id; row exists |
| `create_user` duplicate email | same email twice | Second call raises `sqlite3.IntegrityError` |
| `get_user_by_email` found | existing email | Returns a row with matching `name` |
| `get_user_by_email` not found | `"nobody@x.com"` | Returns `None` |
| `get_user_by_email` case-sensitive | `"A@X.com"` when `a@x.com` exists | Returns `None` (lookup expects normalized input) |

### Unit tests: validation (`validate_registration`)

Parametrize over each row in the Validation table: a valid input returns `None`; each invalid input returns the exact message listed in the Edge Cases table.

Include boundary values:
- name of 1 and 100 characters (valid), 101 (invalid)
- password of 7 (invalid), 8 (valid), 128 (valid), 129 (invalid)
- email of 254 characters (valid), 255 (invalid)
- email `a@b.c` (valid, minimal), `a@b` (invalid), `a b@c.com` (invalid), `@c.com` (invalid)

### Route tests

| Test | Request | Expected |
| --- | --- | --- |
| GET renders form | `GET /register` | 200; body contains `Create your account` and `name="email"` |
| Successful register | POST valid data | 302; `Location` ends with `/login`; one new row |
| Stored hash verifies | POST valid data, then read row | `check_password_hash` is True |
| Empty name | POST name `"   "` | 400; body contains "Full name is required."; row count unchanged |
| Malformed email | POST `"not-an-email"` | 400; body contains "Please enter a valid email address." |
| Short password | POST password `"1234567"` | 400; body contains "at least 8 characters" |
| Pre-fill on error | POST invalid password with valid name and email | Body contains `value="Priya Sharma"` and the email; password input has no `value` |
| Duplicate email | POST `demo@spendly.com` | 409; body contains "already exists" |
| Duplicate, uppercase | POST `DEMO@SPENDLY.COM` | 409 |
| Email normalized | POST `"  New@Example.com  "` | 302; stored as `new@example.com` |
| Missing fields | POST with no body | 400 |
| Seed unchanged | Run `seed_db()` on empty DB, then again | 1 user, 8 expenses after both runs |

### Manual checks

1. Run `python app.py`, open `http://localhost:5001/register`.
2. Submit the form empty. The browser's own "required" message appears and no request is sent.
3. Enter `demo@spendly.com` with a valid name and password. The page shows "An account with this email already exists."
4. Enter a new email, name, and an 8-character password. The browser lands on `/login`.
5. Open `spendly.db` in the SQLite CLI and confirm the new row and a `pbkdf2:sha256:` hash.
6. Repeat step 4 with the same email. The duplicate message appears.

## Dependencies & Considerations

### Existing code this depends on
- `database/db.py`: `get_db()` and the `users` table. Must be complete (Step 1, see `.claude/specs/01-database-setup.md`).
- `seed_db()`: uses the same password hashing method. Changing it would split the hashing convention.
- `templates/register.html`: its `error` block and form field names (`name`, `email`, `password`) are used by the route. Renaming any field breaks registration.
- `templates/login.html` and the `/login` route: the success redirect target. The `/login` route exists as a page, but login form handling is not part of this feature. Until login is built, the redirect lands on a page that cannot sign in yet. This is expected.

### Existing code this could break
- `app.py` route `/register` currently returns `405` for `POST`. Changing the methods is the intended change.
- `app.py` import-time `init_db()` and `seed_db()`: unchanged, but they make tests harder (see Testing).

### New dependencies
- None. Everything uses `werkzeug`, `flask`, and `sqlite3`, which are already in use.

### Migration, rollout, and backward compatibility
- No schema change, no data migration.
- Existing `users` rows are unaffected.
- Rolling back means restoring the `GET`-only route. No data cleanup is needed, though any accounts created during the feature stay in the table.

### Privacy and security trade-offs
- **Account enumeration:** the `409` response tells anyone who submits an email whether that account exists. This is accepted for now because the form is the only way to learn it and the app has no rate limiting. A later change could return a generic "check your email" message, but that needs email verification to be useful.
- **No CSRF protection:** the app has no CSRF tokens. Adding Flask-WTF or a hand-written token would be a new dependency or a larger change, so it is out of scope. Flag for a later security pass.
- **No rate limiting:** registration can be called repeatedly. Out of scope.
- **Password policy:** length only. NIST guidance favors length over complexity rules, and this matches the template placeholder.
- **Personal data:** names and emails are personal data. They are stored in plain text (as is the schema), and must not be logged or sent to third parties.
- **Logging:** no logging of form values is added.

### Performance
- Two indexed lookups per registration: the email check and the insert, which both use the `UNIQUE` index on `email`. Fine for this app's scale.
- `pbkdf2:sha256` is deliberately slow (about 0.1 to 0.5 seconds on typical hardware). This is acceptable for a registration request.

### Code structure
- Keep validation in a plain function so it can be unit-tested without a request context.
- Do not add a new blueprint or new module for this feature. The app is a single `app.py` with helpers in `database/db.py`, and that should stay consistent.

## Open Questions

1. **Auto-login after registration?** The spec redirects to `/login` (no session is created). Should the user be signed in automatically once login and sessions exist? This needs a `secret_key` in `app.py`, which is not set yet and is out of scope here.
2. **Confirm password field?** The template has only one password input. Should a confirm field be added? This spec assumes no.
3. **Name length limit:** 100 characters is a judgment call. Confirm or change.
4. **Should the password maximum of 128 be raised or removed?** The current value is chosen to limit hashing cost. Confirm it is acceptable.
5. **Is the 409 duplicate message acceptable given the account enumeration trade-off**, or should it be generic?
6. **Test layout:** this spec creates `tests/` at the project root. Confirm that is the preferred location.
