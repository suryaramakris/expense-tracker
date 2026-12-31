# Feature Spec: Date Filter on Profile Page

## Feature Overview

The date filter lets a signed-in user choose which period their profile page covers. It offers three presets (**All time**, **This month**, **Last 3 months**) and a **Custom range** with a start and an end date.

The filter sits on the existing `/profile` page, at the top of the right-hand column, above "Spending by category". It applies to every expense figure on the page: the three stats on the green cover, the category table and the recent expenses table. The user's name, email and "Member since" line are not affected.

The selected period lives in the URL query string, so a filtered view can be reloaded, bookmarked and reached with the Back button. With no query string the page shows all time, exactly as it does today. The feature works without JavaScript.

## Problem Statement

`/profile` always summarises every expense the user has ever recorded. `get_category_totals(user_id)` and `get_recent_expenses(user_id, limit)` in `database/db.py` filter only on `user_id`, and `profile()` in `app.py` reads no request input.

As history builds up, the all-time total stops answering the usual question, "how much did I spend this month?". The recent expenses table shows only the 10 newest rows, so older activity cannot be reached from the page at all.

The data needed is already there: `expenses.date` is stored as `YYYY-MM-DD` text, and the index `idx_expenses_user_date` covers `(user_id, date)`.

## Goals & Expected Outcomes

- **Users can see one period's spending.** For any selected period, total, count, top category and category rows match a direct SQL query with the same user and dates.
- **All figures agree.** The cover stats and both tables always use the same period.
- **The period is always stated.** The cover names the period its figures cover.
- **Common periods take one click.** Each preset is a single link.
- **Views are shareable by URL.** Reloading a filtered URL gives the same period selection.
- **Bad input is explained.** An invalid custom range shows a specific message and never causes a `500`.
- **Default behavior is preserved.** `GET /profile` with no parameters shows the same figures as before, and all 103 existing tests pass unmodified.

## Functional Requirements

### Selecting a period

- **FR-1:** `GET /profile` must read three optional query parameters: `range`, `from` and `to`. No other parameter may affect the page.
- **FR-2:** `range` accepts exactly these case-sensitive values:

  | Value | Label | Start | End |
  | --- | --- | --- | --- |
  | `all` | All time | none | none |
  | `this-month` | This month | first day of the current month | last day of the current month |
  | `last-3-months` | Last 3 months | first day of the month two months before the current one | last day of the current month |
  | `custom` | Custom range | `from` | `to` |

- **FR-3:** "Last 3 months" means three whole calendar months, including the current one. If today is 2026-12-31, it is 2026-10-01 to 2026-12-31. If today is 2026-01-15, it is 2025-11-01 to 2026-01-31.
- **FR-4:** A missing, empty or unknown `range` must be treated as `all`, with status `200` and no error.
- **FR-5:** `from` and `to` must be ignored unless `range` is `custom`.
- **FR-6:** Both ends of a range are inclusive. An expense dated on the start or end date is counted.
- **FR-7:** "Today" is the server's local date, `date.today()`, as already used by `seed_db()`.

### Applying the period

- **FR-8:** "Total spent", "Expenses", "Top category" and the "Spending by category" table must include only expenses in the period. Shares are percentages of the period's total, not the all-time total.
- **FR-9:** "Recent expenses" must show the newest 10 expenses within the period, ordered by `date` descending, then `id` descending.
- **FR-10:** `all` must apply no date condition, so rows whose stored date is malformed are still included.

### Filter controls

- **FR-11:** The filter must be the first element inside `.profile-pages`. It shows the preset links in this order: "All time", "This month", "Last 3 months", followed by a "Custom range" control.
- **FR-12:** Presets must be plain links. "All time" links to `/profile` with no query string. The others link to `/profile?range=this-month` and `/profile?range=last-3-months`.
- **FR-13:** "Custom range" must be a `<details>` element containing a `GET` form with two date inputs, labelled "From" and "To", and an "Apply" button. It is closed by default and open when `range=custom`, including when there is an error.
- **FR-14:** Exactly one option must be marked as active, matching the figures shown. An active preset link has `aria-current="true"`. For a valid custom range, no preset has `aria-current`, and the `<details>` element has the class `is-active`.
- **FR-15:** After a custom range is submitted, valid or not, both inputs must be filled with the submitted values. For every other range they are empty.
- **FR-16:** The cover must show a line `Period: <label>` between the header and the stats. The label is `All time` for `all`. For every other range it is the start and end dates formatted by `format_date` and joined by ` – ` (en dash with spaces), for example `Period: 01 Dec 2026 – 31 Dec 2026`. If start equals end, the single date is shown once.

### Errors and empty periods

- **FR-17:** An invalid custom range must return `400` and render the profile page with one error message above the custom form (messages are under "Validation & Business Rules"). The figures fall back to all time, "All time" is marked active, and the cover reads `Period: All time`.
- **FR-18:** When a period other than `all` has no expenses, both tables are replaced by `<p class="empty-state">No expenses in this period.</p>`, and the stats show `₹0.00`, `0` and `—`. When the range is `all`, the existing text "No expenses yet." is kept.

### Unchanged behavior

- **FR-19:** `/profile` must still require a signed-in user, accept only `GET` (`POST` returns `405`), clear a session whose user no longer exists, and take the user id only from `session["user_id"]`.
- **FR-20:** The page must stay read-only. The filter form uses `GET` and nothing is written to the database or session. This replaces the "contains no form" rule in FR-19 of `.claude/specs/profile-page-designs.md`.

## Technical Requirements

### Components

| File | Change |
| --- | --- |
| `app.py` | Import `calendar` and add `date` to the `datetime` import. Add `DATE_RE`, `parse_iso_date`, `month_range` and `resolve_period` to the "Profile helpers" section. Update `profile()`. |
| `database/db.py` | Add the private helper `_date_conditions`. Add optional `start` and `end` arguments to `get_category_totals` and `get_recent_expenses`. |
| `templates/profile.html` | Add the filter, the period line and the new empty-state text. |
| `static/css/style.css` | Add filter styles inside the existing "Profile" section, before its media queries. Add phone rules to that section's `max-width: 600px` query. |
| `tests/test_profile_date_filter.py` | **New.** Tests for this feature. |

No other files change. `static/js/main.js`, `requirements.txt` and `templates/base.html` stay as they are.

### Routes / APIs

| Method | Path | Request | Response |
| --- | --- | --- | --- |
| GET | `/profile` | Query: `range`, `from`, `to`, all optional | `200` with the page. `400` with the page and an error for an invalid custom range. `302` to `/login` if signed out or the user is missing. |
| POST | `/profile` | n/a | `405` |

Helpers for `app.py`. The code must run on Python 3.9, the version in `venv`:

```python
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def parse_iso_date(value):
    """'2026-03-05' -> date(2026, 3, 5). Returns None unless it is a real
    date in exactly YYYY-MM-DD form."""
    if not DATE_RE.fullmatch(value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def month_range(today, months):
    """Return (first day, last day) of the `months` calendar months ending
    with today's month."""
    year, month0 = divmod(today.year * 12 + today.month - months, 12)
    last_day = calendar.monthrange(today.year, today.month)[1]
    return date(year, month0 + 1, 1), today.replace(day=last_day)


def resolve_period(args, today):
    """Turn /profile query parameters into the period to show.
    Pure function: `args` is any mapping with .get(), `today` is a date.
    start and end are 'YYYY-MM-DD' strings, or None for all time."""
    period = {"key": "all", "start": None, "end": None, "label": "All time",
              "error": None, "custom_open": False, "from_value": "", "to_value": ""}
    key = args.get("range", "")

    if key == "this-month":
        start, end = month_range(today, 1)
    elif key == "last-3-months":
        start, end = month_range(today, 3)
    elif key == "custom":
        from_value = args.get("from", "").strip()
        to_value = args.get("to", "").strip()
        period.update(custom_open=True, from_value=from_value, to_value=to_value)
        if not from_value or not to_value:
            period["error"] = "Please choose both a start and an end date."
            return period
        start, end = parse_iso_date(from_value), parse_iso_date(to_value)
        if start is None or end is None:
            period["error"] = "Please enter valid dates."
            return period
        if start > end:
            period["error"] = "Start date must be on or before the end date."
            return period
    else:
        return period

    start, end = start.isoformat(), end.isoformat()
    label = format_date(start)
    if start != end:
        label += " – " + format_date(end)
    period.update(key=key, start=start, end=end, label=label)
    return period
```

Changes in `profile()`, after the existing missing-user check:

- `period = resolve_period(request.args, date.today())`
- Pass `period["start"]` and `period["end"]` as `start` and `end` to both `get_category_totals` and `get_recent_expenses`.
- Pass `period=period` to the template along with the existing variables.
- Return the rendered page with status `400 if period["error"] else 200`.

### Data models

No schema change and no migration. The feature reads the existing `expenses.date` column (`TEXT NOT NULL`, `YYYY-MM-DD`). Text comparison of dates in this format matches calendar order. The existing index serves the filtered queries:

```sql
CREATE INDEX IF NOT EXISTS idx_expenses_user_date ON expenses (user_id, date);
```

### Services & integrations

No external services or new packages. Helper and queries for `database/db.py`:

```python
def _date_conditions(start, end):
    """Return (sql, params) limiting `date` to start..end inclusive.
    Either may be None for no limit. The sql is built from fixed text only."""
    sql, params = "", []
    if start is not None:
        sql += " AND date >= ?"
        params.append(start)
    if end is not None:
        sql += " AND date <= ?"
        params.append(end)
    return sql, params
```

- `get_category_totals(user_id, start=None, end=None)`: append the returned SQL directly after `WHERE user_id = ?`. Parameters are `[user_id, *params]`.
- `get_recent_expenses(user_id, limit, start=None, end=None)`: the same. Parameters are `[user_id, *params, limit]`.
- Column lists, grouping, ordering and return types do not change. Calls without `start` and `end` behave as they do now.

Reuse these existing helpers unchanged: `format_date`, `format_currency`, `summarize_categories`, `format_member_since`, `get_user_by_id`, `login_required`.

### Template and styles

Period line, in `.profile-cover` between `</header>` and `.stats-grid`:

```html
<p class="profile-period">Period: {{ period.label }}</p>
```

Filter, first inside `.profile-pages`:

```html
<div class="profile-filter" role="group" aria-label="Filter expenses by date">
    <a href="{{ url_for('profile') }}" class="profile-filter-link"
       {% if period.key == 'all' %}aria-current="true"{% endif %}>All time</a>
    <a href="{{ url_for('profile', range='this-month') }}" class="profile-filter-link"
       {% if period.key == 'this-month' %}aria-current="true"{% endif %}>This month</a>
    <a href="{{ url_for('profile', range='last-3-months') }}" class="profile-filter-link"
       {% if period.key == 'last-3-months' %}aria-current="true"{% endif %}>Last 3 months</a>
    <details class="profile-filter-custom{% if period.key == 'custom' %} is-active{% endif %}"
             {% if period.custom_open %}open{% endif %}>
        <summary class="profile-filter-link">Custom range</summary>
        {% if period.error %}
        <p class="auth-error" id="period-error" role="alert">{{ period.error }}</p>
        {% endif %}
        <form method="get" action="{{ url_for('profile') }}" class="profile-filter-form">
            <input type="hidden" name="range" value="custom">
            <div class="form-group">
                <label for="period-from">From</label>
                <input type="date" id="period-from" name="from" class="form-input" required
                       value="{{ period.from_value }}"
                       {% if period.error %}aria-describedby="period-error"{% endif %}>
            </div>
            <div class="form-group">
                <label for="period-to">To</label>
                <input type="date" id="period-to" name="to" class="form-input" required
                       value="{{ period.to_value }}"
                       {% if period.error %}aria-describedby="period-error"{% endif %}>
            </div>
            <button type="submit" class="profile-filter-apply">Apply</button>
        </form>
    </details>
</div>
```

Both empty-state paragraphs become `{{ 'No expenses yet.' if period.key == 'all' else 'No expenses in this period.' }}`.

Style rules:

- Use existing tokens only, with no inline `style=` attributes, no shadows and no new colors.
- `.profile-filter` is a wrapping flex row with space below it, separating it from the first table. When `<details>` is open, it takes the full row width.
- `.profile-filter-link` uses `--ink-muted` text at 0.9rem, a `1px solid var(--border)` outline and `--radius-sm`. It has a pointer cursor and is at least 40px tall.
- The active option (`[aria-current="true"]`, and `.is-active > summary`) has an `--accent` background with `--paper` text.
- `.profile-period` uses `--accent-light` at 0.9rem, like `.profile-meta`.
- `.profile-filter-apply` follows `.btn-submit` (`--ink` background, `--accent` on hover) but is not full width above 600px.
- Links, the summary, both inputs and the button must have `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }`, scoped to the new classes.
- "From", "To" and "Apply" sit on one row above 600px. At 600px and below they stack at full width, and the page must not scroll horizontally at 360px.

### Security

- **SQL injection:** dates reach SQL only after `parse_iso_date` accepts them, and always through `?` placeholders. No request text is concatenated into SQL.
- **Escaping:** `from_value` and `to_value` echo user input and must rely on Jinja2 autoescaping inside quoted attributes. Do not use `|safe`. Error messages are fixed strings that never contain user input.
- **Access:** the filter narrows rows within `WHERE user_id = ?` and can never widen access. The user id still comes only from the session.
- **CSRF:** not applicable, since the form is a read-only `GET`.
- **Passwords and sessions:** no change.

## User Flow

### Main path: choose a preset

1. The user opens `/profile`. "All time" is active, the cover reads "Period: All time", and all figures cover every expense.
2. The user clicks "This month". The browser requests `/profile?range=this-month`.
3. The server works out the month's first and last day and runs both queries with those dates.
4. The page reloads with "This month" active, the dates on the cover, and updated stats and tables.
5. The user clicks "All time" and returns to `/profile`.

### Alternative path A: custom range

1. The user clicks "Custom range". The browser opens the form without a page load.
2. The user picks 1 March 2026 and 31 March 2026 and clicks "Apply".
3. The browser requests `/profile?range=custom&from=2026-03-01&to=2026-03-31`.
4. The page shows that period. The form stays open with both dates filled in, and the cover reads "Period: 01 Mar 2026 – 31 Mar 2026".

### Alternative path B: invalid custom range

1. The user enters a start date later than the end date and clicks "Apply".
2. The server returns `400`. The form is open, keeps both dates and shows "Start date must be on or before the end date."
3. The figures show all time and are labelled that way. The user corrects the dates and applies again.

### Alternative path C: no expenses in the period

1. The user picks a period with no expenses.
2. The stats show `₹0.00`, `0` and `—`, and both sections read "No expenses in this period." The filter stays available.

### Alternative path D: signed out

1. A signed-out visitor opens `/profile?range=this-month` and is redirected to `/login` with `302`.
2. After signing in they land on `/profile` showing all time. The filter is not carried through login.

## Edge Cases & Error Handling

| # | Scenario | Trigger | Expected behavior | Status | Shown to user |
| --- | --- | --- | --- | --- | --- |
| 1 | No parameters | `/profile` | All time | 200 | Same figures as today |
| 2 | Empty or unknown range | `?range=`, `?range=bogus`, `?range=ALL` | All time | 200 | No error |
| 3 | Dates without `range=custom` | `?from=2026-01-01&to=2026-01-31` | Dates ignored | 200 | All time |
| 4 | Empty input | `?range=custom`, or either date blank or whitespace | All-time fallback | 400 | "Please choose both a start and an end date." |
| 5 | Wrong format | `05/03/2026`, `2026-3-5`, `20260305`, `abc` | All-time fallback | 400 | "Please enter valid dates." |
| 6 | Impossible date | `2026-02-30`, `0000-01-01` | All-time fallback | 400 | "Please enter valid dates." |
| 7 | Start after end | `from=2026-03-31&to=2026-03-01` | All-time fallback | 400 | "Start date must be on or before the end date." |
| 8 | Single day | `from` equals `to` | That day's expenses | 200 | One date in the period line |
| 9 | Boundary dates | Expenses exactly on start and end | Both included | 200 | Normal |
| 10 | Future dates | Range or expense later than today | Allowed. Later days of the current month count in both presets. | 200 | Normal |
| 11 | Year boundary | "Last 3 months" in January or February | Starts in the previous year | 200 | Normal |
| 12 | Leap year | "This month" in February 2028 | Ends on 29 February | 200 | Normal |
| 13 | No matching expenses | Empty period | Zero stats | 200 | "No expenses in this period." |
| 14 | No expenses at all | New account, all time | Unchanged | 200 | "No expenses yet." |
| 15 | More than 10 matches | 11 or more in the period | Stats count all; recent shows 10 | 200 | Normal |
| 16 | Malformed stored date | `expenses.date` is not `YYYY-MM-DD` | Always included in all time. In other periods it follows plain text comparison. | 200 | Raw stored value |
| 17 | Duplicate parameters | `?range=this-month&range=all` | First value wins (`request.args.get`) | 200 | This month |
| 18 | Injection or markup | `from=' OR 1=1 --`, `from="><script>` | Rejected as invalid, echoed escaped | 400 | "Please enter valid dates." |
| 19 | Another user's id | `?range=all&user_id=2` | `user_id` ignored | 200 | Own data only |
| 20 | Signed out | No session | Redirect to `/login` | 302 | Login form |
| 21 | Missing user record | Session user not in `users` | Session cleared, redirect to `/login` | 302 | Login form |
| 22 | Database error | SQLite raises an error | Not caught, as on the current page | 500 | Flask default page |

## Validation & Business Rules

Custom range checks run in this order on the server, and only the first failure is reported:

| Order | Rule | Message | Enforced |
| --- | --- | --- | --- |
| 1 | Both dates present after trimming | "Please choose both a start and an end date." | Server; client via `required` |
| 2 | Both match `[0-9]{4}-[0-9]{2}-[0-9]{2}` in full and are real calendar dates | "Please enter valid dates." | Server; client via `type="date"` |
| 3 | Start is on or before end | "Start date must be on or before the end date." | Server only |

Other rules:

- Ranges are inclusive at both ends (database, `>=` and `<=`).
- There is no maximum range length and no limit on past or future dates.
- `range` is matched against fixed values and never used in SQL (server).
- The recent table is limited to 10 rows (database, `LIMIT`).
- Client checks are for convenience. The server must validate every request.

## Acceptance Criteria

- [ ] `/profile` with no parameters shows the same figures as before, with "All time" active.
- [ ] `?range=this-month` counts expenses on the first and last day of the current month and excludes the days either side.
- [ ] `?range=last-3-months` covers exactly the current calendar month and the two before it.
- [ ] A valid custom range includes expenses on both boundary dates and excludes the days either side.
- [ ] Total, count, top category, category rows and recent expenses all reflect the same period.
- [ ] Category shares are calculated from the period's total.
- [ ] The recent table shows at most the 10 newest expenses in the period, while the count includes all of them.
- [ ] The cover shows the correct `Period:` line for every range, including a single day.
- [ ] Exactly one filter option is marked active on every page view.
- [ ] Each of the three validation rules returns `400` with its exact message, keeps the submitted values and shows all-time figures.
- [ ] An unknown `range` returns `200` and shows all time.
- [ ] An empty period shows "No expenses in this period." twice, and an account with no expenses still shows "No expenses yet." twice for all time.
- [ ] Another user's expenses never appear under any filter.
- [ ] SQL and HTML injection strings in `from` and `to` return `400` and are rendered escaped.
- [ ] A signed-out request with filter parameters redirects to `/login`.
- [ ] Every filter option works with JavaScript disabled and by keyboard alone, with visible focus.
- [ ] At 360px wide the filter and form fit without horizontal page scrolling.
- [ ] All existing tests pass without modification.

## Testing Requirements

Add `tests/test_profile_date_filter.py`. Use the `tmp_db` and `app` fixtures from `tests/conftest.py` and the pytest-flask `client` fixture. Do not import `app` at module level. Follow the `app_mod`, `user_a`, `user_b`, `add_expense` and `sign_in` patterns in `tests/test_profile.py`.

### Unit tests

- `parse_iso_date`: `"2026-03-05"` gives `date(2026, 3, 5)`. `""`, `"2026-3-5"`, `"20260305"`, `"2026-02-30"`, `"0000-01-01"` and `"abc"` give `None`.
- `month_range`:

  | today | months | Expected |
  | --- | --- | --- |
  | 2026-12-31 | 1 | 2026-12-01, 2026-12-31 |
  | 2026-12-31 | 3 | 2026-10-01, 2026-12-31 |
  | 2026-01-15 | 3 | 2025-11-01, 2026-01-31 |
  | 2026-02-10 | 3 | 2025-12-01, 2026-02-28 |
  | 2028-02-10 | 1 | 2028-02-01, 2028-02-29 |

- `resolve_period`: pass a plain dict and a fixed `today`. Cover every `range` value, unknown and missing values, ignored dates, each error, trimming, the single-day label and the two-date label.
- `get_category_totals` and `get_recent_expenses`: with no dates, both dates, only `start` and only `end`; inclusive boundaries; user isolation; and `limit` applied after filtering.

### Integration / route tests

- Custom range: totals, count, shares, rows, period line, active state and refilled inputs.
- Each validation error: status `400`, exact message, all-time figures, and nothing raised.
- Presets: add one expense dated `date.today()` and one dated `2000-01-01`, then check that only the first is counted. Exact month boundaries belong in the `month_range` tests, so route tests do not depend on the calendar.
- Empty period text, compared with empty account text.
- Signed out, missing user, `POST`, another user's data, and injection strings.

### Manual checks

1. Sign in as `demo@spendly.com` / `demo123` and click each preset. Check the active state, period line and figures.
2. Apply a custom range, reload, then use Back. Check that the figures match the URL each time.
3. Apply a range with the start after the end and check the message.
4. Repeat at 360px and 900px wide, by keyboard only, and with JavaScript disabled.

Run the new file with `venv/bin/python -m pytest tests/test_profile_date_filter.py -q`, then the full suite with `venv/bin/python -m pytest -q`.

## Dependencies & Considerations

- **Depends on:** the profile page (`.claude/specs/profile-page-designs.md`), `login_required`, and the `expenses` table with its index.
- **Could break:** `tests/test_profile.py` checks the page text. In particular, "No expenses yet." must appear exactly twice for an empty account, no `<th` may appear there, and the cover must keep its stat order. The `Period:` line must therefore not contain "Total spent", "Expenses" or "Top category".
- **New packages:** none. `calendar` is in the standard library.
- **Migration and compatibility:** none needed. New function arguments are optional and `/profile` keeps its default behavior.
- **Performance:** each view still runs two expense queries, and both can use `idx_expenses_user_date` for the date range.
- **Privacy and logging:** selected dates appear in the URL, so they reach browser history and server access logs. They contain no amounts or identity. The route must not add logging.
- **Trade-off:** the recent table stays capped at 10 rows for every period. Pagination is out of scope, as are filters by category or amount and remembering the last period between visits.

## Open Questions

Resolved before implementation:

1. **Default period:** `/profile` opens on "All time", matching the existing behavior.
2. **Last 3 months:** three calendar months including the current one (for example 1 Oct to 31 Dec 2026).
3. **Time zone:** "today" is the server's local date. Users have no time zone setting, so this is accepted.
