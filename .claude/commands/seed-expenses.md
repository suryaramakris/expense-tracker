---
description: Create dummy expenses for an existing user in the Spendly database.
argument-hint: <user_id> <count> <months>
allowed-tools: Read, Bash (Python3:*)
---
Arguments: `$ARGUMENTS`

Expected form: `<user_id> <count> <months>`

- `user_id`: the `id` of an existing row in `users` (integer, >= 1)
- `count`: how many expenses to create (integer, 1 to 1000)
- `months`: the timeline in months over which the expenses are randomly spread, counting back from today (integer, 1 to 60)

Example: `/seed-expenses 2 50 6` creates 50 expenses for user 2, spread over the last 6 months.

## Table schema

The `expenses` table (from `spendly.db`):

```sql
CREATE TABLE expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    amount      REAL NOT NULL,
    category    TEXT NOT NULL,
    date        TEXT NOT NULL,
    description TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);
```

Do not insert `id` or `created_at`; let SQLite fill them in.

## Validation (do this before any insert)

1. Parse `$ARGUMENTS` into exactly three tokens. If there are fewer or more than three, or any token is not a whole number in its allowed range, stop.
2. Confirm the user exists:
   `sqlite3 spendly.db "SELECT id, name FROM users WHERE id = <user_id>;"`
   If nothing is returned, stop.
3. If any check fails, insert nothing. Print the usage line above, name the specific problem (for example "months must be between 1 and 60, got 0", or "user 99 does not exist"), and list the existing user ids with `sqlite3 spendly.db "SELECT id, name FROM users;"` so the user can pick a valid one.
4. If the arguments are missing entirely, print the usage and the list of user ids. Do not guess values.

## Generating the rows

For each of the `count` expenses:

- **date**: pick a random day between today and `months` months ago (inclusive), and store it as `YYYY-MM-DD` text, the same format `database/db.py` uses.
- **category**: one of `Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`. These are the categories the app already uses.
- **amount**: a random value between 5.00 and 500.00, rounded to two decimals, stored as REAL.
- **description**: a short, realistic note that matches the category (for example "Lunch" for Food, "Monthly bus pass" for Transport, "Electricity" for Bills, "Pharmacy" for Health, "Movie night" for Entertainment, "Clothes" for Shopping, "Miscellaneous" for Other). Use `NULL` if you prefer.

## Inserting

Insert all rows in one transaction. Bind the values as parameters rather than building SQL strings, so quotes in descriptions cannot break the statement. Use the project's Python, which has werkzeug and the standard `sqlite3` module:

```
venv/bin/python - <<'EOF'
import sqlite3
conn = sqlite3.connect("spendly.db")
conn.executemany(
    "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
    rows,  # list of (user_id, amount, category, date, description) tuples
)
conn.commit()
conn.close()
EOF
```

If the insert fails partway, the `commit()` never runs and nothing is saved. Report the error and do not retry blindly.

## Verify

```
sqlite3 -header spendly.db "SELECT COUNT(*) AS total, MIN(date) AS earliest, MAX(date) AS latest FROM expenses WHERE user_id = <user_id>;"
```

Check that the number of new rows equals `count` and that all dates fall within the requested timeline.

## Rules

- Only modify `spendly.db`. Do not change any other file, including `database/db.py`, the schema, or other commands.
- Do not create or modify rows in `users`.
- Never insert more than one batch per invocation, and never run the command twice for the same arguments without the user asking.
- When done, report: the user id and name, how many expenses were inserted, the date range covered, and the total amount inserted.
