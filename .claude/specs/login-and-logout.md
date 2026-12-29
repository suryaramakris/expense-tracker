# Feature Spec: User Login and Logout

## Feature Overview

Login lets a registered user prove who they are by submitting their email and password on the existing `/login` page. On success, the server stores the user's identity in a signed session cookie, so later requests know who is signed in. Logout clears that session.

Login is the second step in the account lifecycle. Registration (see `.claude/specs/registration.md`) creates accounts. This feature lets those accounts sign in. The profile page, expense pages, and every per-user query depend on knowing the current user, so this feature introduces the session mechanism that they will all use.

The `/login` route and `templates/login.html` already exist and render the form, but the page cannot submit. The `/logout` route is a placeholder that returns `"Logout — coming in Step 3"`.

## Problem Statement

`templates/login.html` posts to `/login`, but `app.py` only defines `GET` for that route (`app.py:72-74`). Submitting the form returns `405 Method Not Allowed`, so no registered user can sign in. There is no way to tell which user a request belongs to, so the expense features cannot be scoped to an account.

The app also has no `secret_key` (`app.py` never sets `app.secret_key`), so Flask's `session` cannot be used yet.

## Goals & Expected Outcomes

- **Registered users can sign in from the UI.** A user with valid credentials is signed in and redirected to the home page (`/`).
- **Wrong credentials reveal nothing.** The same message and status are returned whether the email is unknown or the password is wrong.
- **Sessions are protected.** The session cookie is signed, not readable by JavaScript, and not sent on cross-site requests.
- **Users can sign out.** Logout clears the session, and the user is no longer treated as signed in.
- **Existing behavior is unchanged.** Registration, the landing page, the terms and privacy pages, the demo seed, and the remaining placeholder routes keep working.

## Functional Requirements

- **FR-1:** `/login` must accept both `GET` and `POST`. `GET` renders the form as it does today, unless the visitor is already signed in (see FR-9).
- **FR-2:** On `POST`, the server reads `email` and `password` from the form body. Missing keys are treated as empty strings.
- **FR-3:** `email` is trimmed and converted to lowercase before lookup. This matches the normalization used at registration (`app.py`, `register()`).
- **FR-4:** `password` is not trimmed. It is compared exactly as submitted.
- **FR-5:** If `email` or `password` is empty after normalization, no lookup is made. The response re-renders `login.html` with HTTP status `400`, the error "Please enter your email and password.", and the `email` value pre-filled. The password field is never pre-filled.
- **FR-6:** The server looks up the user with `get_user_by_email(email)` and checks the password with `werkzeug.security.check_password_hash(user["password_hash"], password)`.
- **FR-7:** If the email is unknown or the password does not match, the response re-renders `login.html` with HTTP status `401`, the error "Invalid email or password.", and the `email` value pre-filled. The same message and status are used for both causes (see FR-8 and Security).
- **FR-8:** When the email is unknown, the server still runs `check_password_hash` against a fixed dummy hash, so the response time does not reveal whether the account exists.
- **FR-9:** If a signed-in visitor sends `GET /login`, the response is a `302` redirect to `/`. The form is not shown.
- **FR-10:** On a successful password check, the server clears any existing session data, then sets `session["user_id"]` to the user's `id` and `session["user_name"]` to the user's `name`. It then responds with a `302` redirect to `/`.
- **FR-11:** `GET /logout` clears the session (`session.clear()`) and responds with a `302` redirect to `/`. It works whether or not the visitor is signed in. It does not require `POST` (see Security for the trade-off).
- **FR-12:** The session cookie is configured with `SESSION_COOKIE_HTTPONLY = True` and `SESSION_COOKIE_SAMESITE = "Lax"`.
- **FR-13:** `app.secret_key` is read from the environment variable `SECRET_KEY`. If the variable is not set, the app generates a random key at startup with `secrets.token_hex(32)` and logs a warning that sessions will not survive a restart. The key is never hard-coded in the source.
- **FR-14:** A `login_required` decorator is added to `app.py`. It redirects a visitor with no `session["user_id"]` to `/login` with status `302`. It is defined for later features. It is not applied to any existing route in this feature (see Technical Requirements).
- **FR-15:** When a visitor is signed in, the navbar in `templates/base.html` shows "Log out" (`/logout`) in place of "Sign in" and "Get started". When signed out, the navbar is unchanged.
- **FR-16:** The error message is rendered in the existing `.auth-error` block of `login.html`. No new UI pattern is introduced.
- **FR-17:** A signed-in visitor who sends `GET /register` or `POST /register` is redirected with `302` to `/`. No form is shown and no user row is inserted.

## Technical Requirements

### Components

| File | Change |
| --- | --- |
| `app.py` | Import `session`, `check_password_hash`, `os`, `secrets`, and `functools.wraps`. Set `app.secret_key` and the session cookie config. Replace the `/login` route with a `GET`/`POST` handler. Replace the `/logout` placeholder. Add `login_required`. Keep all other routes unchanged. |
| `database/db.py` | No change. `get_user_by_email(email)` already exists and returns the row or `None`. |
| `templates/login.html` | Add `value="{{ email or '' }}"` to the email input. Add `{% if error %}` block is already present and is reused. Do not add a value to the password input. |
| `templates/base.html` | Show "Log out" when `session.user_id` is set, and "Sign in" and "Get started" otherwise. |
| `tests/test_login.py` (new) | Route and session tests described in "Testing Requirements". |
| `tests/conftest.py` | Add a fixture that sets `app.secret_key` for tests (`"test-secret"`). Existing fixtures are unchanged. |

No other files change. `static/`, the other templates, the schema, and `requirements.txt` stay as they are.

### Routes / APIs

| Method | Path | Request body | Success response | Error responses |
| --- | --- | --- | --- | --- |
| GET | `/login` | none | `200`, renders `login.html` | `302` to `/` if already signed in |
| POST | `/login` | form fields `email`, `password` (`application/x-www-form-urlencoded`) | `302` to `/`, sets session cookie | `400` empty field, re-renders form. `401` wrong credentials, re-renders form. |
| GET | `/logout` | none | `302` to `/`, clears session | none |

The form in `login.html` already uses `method="POST" action="/login"`, so no change to the form action is needed.

### Route logic (`app.py`)

```python
DUMMY_HASH = generate_password_hash("unused-dummy-password", method="pbkdf2:sha256")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if "user_id" in session:
            return redirect(url_for("landing"))
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        return render_template("login.html", error="Please enter your email and password.",
                               email=email), 400

    user = get_user_by_email(email)
    hash_to_check = user["password_hash"] if user else DUMMY_HASH
    password_ok = check_password_hash(hash_to_check, password)

    if not user or not password_ok:
        return render_template("login.html", error="Invalid email or password.",
                               email=email), 401

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("landing"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped
```

Session setup, placed after `app = Flask(__name__)`:

```python
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
```

If `SECRET_KEY` is unset, log a warning at import time. Do not raise, so `python app.py` keeps working in development.

`DUMMY_HASH` is computed once at import time. It is a valid `pbkdf2:sha256` hash, so `check_password_hash` does the same work it does for a real account.

### Data models

No schema change. Login reads the existing `users` columns `id`, `name`, `email`, and `password_hash` (`database/db.py:24-30`). Sessions are stored in the signed cookie, not in the database, so no `sessions` table is added.

**Existing data:** the demo user `demo@spendly.com` / `demo123` (`database/db.py:60-66`) is the first account that can sign in. No migration is needed.

### Services & integrations

- **Flask `session`**: built-in signed cookie. Requires `app.secret_key`.
- **werkzeug.security**: `check_password_hash` to verify. `generate_password_hash` with `method="pbkdf2:sha256"` for `DUMMY_HASH`, matching `seed_db()` and registration.
- **database/db.py**: `get_user_by_email(email)`. Uses a parameterized query.
- No new pip packages. `requirements.txt` stays unchanged.

### Security

- **Credential checks:** the password is verified only with `check_password_hash`. It is never compared with `==`, and it is never stored, logged, or sent back to the template.
- **Enumeration:** one message and one status for unknown email and wrong password, plus the dummy hash check (FR-8).
- **Session integrity:** the cookie is signed with `app.secret_key`. Changing `SECRET_KEY` signs everyone out.
- **Session fixation:** `session.clear()` runs before the user id is written, so any pre-login session data is discarded.
- **Cookie flags:** `HttpOnly` blocks JavaScript access to the cookie. `SameSite=Lax` stops the cookie being sent on cross-site `POST` requests, which covers most CSRF risk for login. `Secure` is not set here, because local development runs over HTTP. It must be enabled before deployment (see Open Questions).
- **Logout by GET:** a third-party page can make a signed-in user log out with an `<img src="/logout">`. The effect is only a sign-out, with no data change. This is accepted for now (see Dependencies & Considerations).
- **SQL injection:** the lookup uses `?` placeholders through `get_user_by_email`.
- **Template escaping:** Jinja2 escapes the pre-filled `email`. Do not use `|safe`.
- **Logging:** do not log email addresses or passwords on failed or successful login.
- **Brute force:** no rate limiting is added in this feature. See Dependencies & Considerations.

## User Flow

### Main path: sign in and sign out

1. The visitor opens `/login` from the navbar "Sign in" link or the "Sign in" link on the register page.
2. The page shows the form: Email address, Password.
3. The visitor enters a registered email and the correct password, then clicks **Sign in**.
4. The browser sends `POST /login`. The server verifies the credentials and sets the session cookie.
5. The browser is redirected to `/`, the landing page. The profile page is not used as the destination until it is built (Step 4).
6. The navbar now shows "Log out" instead of "Sign in" and "Get started".
7. The visitor clicks **Log out**. The browser requests `GET /logout`.
8. The session is cleared and the browser is redirected to `/`. The navbar shows "Sign in" and "Get started" again.

### Alternative path A: wrong password or unknown email

1. The visitor submits a registered email with a wrong password, or an unregistered email.
2. The server re-renders `/login` with "Invalid email or password." (`401`).
3. The email field keeps the typed value. The password field is empty.

### Alternative path B: empty field

1. The visitor submits with one field empty. The browser's own `required` check blocks the request.
2. If the request still reaches the server (for example, with whitespace only), the server re-renders with "Please enter your email and password." (`400`).

### Alternative path C: already signed in

1. A signed-in visitor opens `/login`.
2. The server redirects to `/` (`302`) without showing the form.

### Alternative path D: session expired or cookie cleared

1. A visitor whose cookie was removed, or whose key changed, is treated as signed out.
2. Any route wrapped with `login_required` redirects to `/login`.

### Alternative path E: logout when not signed in

1. A visitor with no session opens `/logout`.
2. The server clears the (empty) session and redirects to `/`. No error is shown.

## Edge Cases & Error Handling

| # | Scenario | Trigger | Expected behavior | Status | Message shown |
| --- | --- | --- | --- | --- | --- |
| 1 | Empty email | `email` is empty after trim | Re-render form, no lookup | 400 | "Please enter your email and password." |
| 2 | Empty password | `password` is empty | Re-render form, no lookup | 400 | "Please enter your email and password." |
| 3 | Both empty | No body or blank fields | Re-render form, no lookup | 400 | "Please enter your email and password." |
| 4 | Unknown email | No user with this normalized email | Dummy hash checked, re-render form | 401 | "Invalid email or password." |
| 5 | Wrong password | User found, hash does not match | Re-render form | 401 | "Invalid email or password." |
| 6 | Email in different case | `DEMO@spendly.com` with correct password | Normalized to lowercase, signs in | 302 | none |
| 7 | Email with surrounding spaces | `"  demo@spendly.com "` | Trimmed, signs in | 302 | none |
| 8 | Password with surrounding spaces | Stored password `"abc12345"`, submitted `" abc12345"` | Not trimmed, so mismatch | 401 | "Invalid email or password." |
| 9 | Email is not a valid format | `"not-an-email"` | No format check at login. Treated as unknown email. | 401 | "Invalid email or password." |
| 10 | SQL-like input | `' OR '1'='1` in email | Parameterized lookup finds nothing | 401 | "Invalid email or password." |
| 11 | Already signed in, GET | Session has `user_id` | Redirect without rendering form | 302 | none |
| 12 | Already signed in, POST | Session has `user_id`, valid credentials | Session replaced with the new user | 302 | none |
| 13 | Logout while signed in | `GET /logout` with session | Session cleared, redirect to landing | 302 | none |
| 14 | Logout while signed out | `GET /logout` with no session | Redirect to landing, no error | 302 | none |
| 15 | Tampered cookie | Cookie edited by hand | Signature check fails, session empty, treated as signed out | 302 or 200 as per route | none |
| 16 | Database error during lookup | SQLite error | Not caught. Flask default 500 page. No session is set. | 500 | Flask default error page |
| 17 | `SECRET_KEY` unset | App started without env var | Random key generated, warning logged, sessions lost on restart | n/a | none |
| 18 | Repeated wrong attempts | Many `POST`s with wrong password | Each returns 401. No lockout in this feature. | 401 | "Invalid email or password." |

## Validation & Business Rules

| Field | Rule | Exact value | Enforced in |
| --- | --- | --- | --- |
| email | Required after trimming | length >= 1 | Server (`login()`) |
| email | Normalization | `strip()` then `lower()`, same as registration | Server |
| email | Format check | None at login. An invalid format simply fails to match. | Not enforced |
| password | Required | length >= 1 | Server |
| password | Length check | None at login. Length rules apply only at registration. | Not enforced |
| password | Trimming | None. Compared as submitted. | Server |
| password | Comparison | `check_password_hash` against stored hash, or `DUMMY_HASH` if no user | Server |
| session | Content | Only `user_id` (int) and `user_name` (str). No password, email, or hash. | Server |
| session | Lifetime | Browser session cookie (no `permanent` flag). Ends when the browser closes. | Flask default |
| session | Cookie flags | `HttpOnly`, `SameSite=Lax` | Server config (FR-12) |
| logout | Effect | `session.clear()` on every call | Server |

## Acceptance Criteria

- [ ] `GET /login` returns `200` and the form when signed out.
- [ ] `POST /login` with the demo credentials (`demo@spendly.com` / `demo123`) returns `302` with `Location` ending in `/`.
- [ ] After a successful POST, `session["user_id"]` equals the user's id and `session["user_name"]` equals "Demo User".
- [ ] A wrong password returns `401`, shows "Invalid email or password.", and sets no session.
- [ ] An unknown email returns `401` with the same message as a wrong password.
- [ ] Empty email or empty password returns `400` and shows "Please enter your email and password.".
- [ ] After a failed login, the email field is pre-filled and the password field is empty.
- [ ] `DEMO@spendly.com` and `"  demo@spendly.com "` with the correct password sign in.
- [ ] `GET /login` while signed in returns `302` to `/`.
- [ ] `GET /register` and `POST /register` while signed in return `302` to `/`, and no user row is inserted.
- [ ] `GET /logout` clears the session and returns `302` to `/`.
- [ ] After logout, `GET /profile` is no longer treated as signed in (the `login_required` decorator, once applied, redirects to `/login`).
- [ ] The session cookie has the `HttpOnly` flag and `SameSite=Lax`.
- [ ] `check_password_hash` is called on the dummy hash when the email is unknown (verified by a test that patches it).
- [ ] The navbar shows "Log out" when signed in and "Sign in" and "Get started" when signed out.
- [ ] Registration still works: `POST /register` with valid data returns `302` to `/login`.
- [ ] `seed_db()` behavior is unchanged.
- [ ] No SQL in `app.py` uses string formatting.
- [ ] `requirements.txt` is unchanged.
- [ ] `pytest` passes, including the existing registration tests.

## Testing Requirements

Pytest and pytest-flask are in `requirements.txt`. The `client` fixture used by `tests/test_registration.py` comes from pytest-flask, which builds it from the `app` fixture in `tests/conftest.py`.

### Setup (`tests/conftest.py`)

- In the `app` fixture, set `flask_app.secret_key = "test-secret"` next to `TESTING = True`, so session cookies can be signed during tests.
- Each login test uses `tmp_db` and seeds its own user with `db.create_user("Test User", "test@example.com", generate_password_hash("secret123", method="pbkdf2:sha256"))`. Tests do not rely on the demo seed.

### Unit tests: `login_required`

| Test | Setup | Expected |
| --- | --- | --- |
| Signed out is redirected | No session | `302` to `/login` |
| Signed in reaches view | `session["user_id"] = 1` via `client.session_transaction()` | `200` from a test-only route registered with the decorator |

### Route tests: `tests/test_login.py`

| Test | Request | Expected |
| --- | --- | --- |
| GET renders form | `GET /login` | `200`; body contains `Welcome back` and `name="password"` |
| Successful login | POST demo credentials | `302` to `/`; `session["user_id"]` set |
| Session content | After successful POST, read `session_transaction()` | Has `user_id` and `user_name`; no `password` key |
| Wrong password | POST right email, wrong password | `401`; body contains "Invalid email or password."; no `user_id` in session |
| Unknown email | POST `nobody@x.com` | `401`; same body text as wrong password |
| Empty fields | POST `email=""`, `password=""` | `400`; body contains "Please enter your email and password." |
| Pre-fill on error | POST right email, wrong password | Body contains `value="test@example.com"`; password input has no `value` |
| Case and spaces | POST `"  TEST@example.com "` and correct password | `302` to `/` |
| Dummy hash on unknown email | Patch `check_password_hash` to record calls; POST unknown email | Called once with `DUMMY_HASH` |
| Already signed in GET | Set session, `GET /login` | `302` to `/` |
| Logout clears session | Set session, `GET /logout` | `302` to `/`; `user_id` absent |
| Logout when signed out | `GET /logout` | `302` to `/` |
| Cookie flags | POST successful login, inspect `Set-Cookie` | Contains `HttpOnly` and `SameSite=Lax` |
| Registration still works | `POST /register` valid data | `302` to `/login` |

### Manual checks

1. Run `python app.py`, open `http://localhost:5001/login`.
2. Submit empty. The browser's "required" message appears and no request is sent.
3. Sign in as `demo@spendly.com` / `demo123`. The browser lands on `/` and the navbar shows "Log out".
4. Reload `/login`. The browser is sent to `/`.
5. Click "Log out". The browser lands on `/` and the navbar shows "Sign in".
6. Sign in with a wrong password. The "Invalid email or password." message appears and the email is still filled in.
7. Open DevTools > Application > Cookies. The session cookie shows `HttpOnly` and `SameSite=Lax`.

## Dependencies & Considerations

### Existing code this depends on
- Registration (`.claude/specs/registration.md`): creates the accounts login checks. Its `pbkdf2:sha256` hashing must match what `check_password_hash` expects. It does, because werkzeug detects the method from the hash string.
- `database/db.py`: `get_user_by_email` and the `users` table.
- `templates/login.html`: its `error` block and the `email` / `password` field names are used by the route.
- `templates/base.html`: its navbar is changed to show logout state (FR-15).
- Login redirects to `/` (the landing page), not `/profile`, because `/profile` is still a placeholder ("Profile page — coming in Step 4."). When the profile feature is built, change the redirect back to `/profile` in `app.py` and in the tests that check it.

### Existing code this could break
- `app.py` route `/login` currently returns `405` for `POST`. Changing the methods is the intended change.
- `app.py` route `/logout` is replaced. Its placeholder text is removed.
- `templates/base.html` is shared by every page. Its navbar change must be checked on the landing, terms, privacy, and register pages.

### New dependencies
- None. `flask.session`, `werkzeug.security`, `secrets`, `os`, and `functools` are already available.

### Migration, rollout, and backward compatibility
- No schema change, no data migration.
- Existing users can sign in immediately after this feature ships.
- Rolling back means restoring the placeholder `/logout` and the `GET`-only `/login`. Sessions issued by the new code become invalid when the route changes only if the key changes; no data cleanup is needed.

### Trade-offs accepted for this feature
- **Logout uses GET:** simple, and matches the existing placeholder. A `POST` logout with a CSRF token is safer and should be considered in the security pass.
- **No rate limiting or lockout:** repeated wrong passwords are not slowed down. A later feature should add per-IP or per-account limits.
- **Random key without `SECRET_KEY`:** restarting the server signs everyone out. This is acceptable in development only.
- **No `Secure` cookie flag:** needed for HTTPS deployment. Enable it when deployment is planned.
- **No "remember me":** sessions end when the browser closes.

### Performance
- One indexed lookup per login (the `UNIQUE` index on `email`), plus one `pbkdf2:sha256` check. The check takes about 0.1 to 0.5 seconds, which is acceptable for a login request.
- The dummy check on unknown emails costs the same time, by design.

### Privacy
- The session holds the user's name, which is personal data. It is stored only in the signed cookie on the user's device and is not logged.
- The password is never stored in the session.

### Code structure
- Keep `login_required` and the session setup in `app.py`, consistent with the single-file route layout. Do not add a blueprint or auth module.
- Do not apply `login_required` to placeholder routes (`/profile`, `/expenses/...`) in this feature. Their owning features apply it when built.

## Open Questions

1. **Redirect target after login:** resolved. Login redirects to `/` until the profile page exists. Change it back to `/profile` when that feature is built.
2. **`SECRET_KEY` in deployment:** confirm the env var name and how it is set in each environment. Should the app refuse to start without it in production?
3. **Logout method:** confirm that `GET /logout` is acceptable for now, or whether it should become a `POST` form in the navbar.
4. **`Secure` cookie flag:** confirm when HTTPS is planned, so `SESSION_COOKIE_SECURE` can be set for that environment.
5. **Rate limiting:** confirm whether it belongs in this feature or a later security feature.
6. **Session lifetime:** confirm browser-session lifetime is acceptable, or whether a fixed timeout is wanted.
7. **Navbar placement:** the navbar change touches `base.html`, which the registration spec did not need. Confirm this is in scope.
