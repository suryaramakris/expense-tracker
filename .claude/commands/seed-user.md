---
description: Create a dummy user in the Spendly database with Indian Demogrphy.

allowed-tools: Read, Bash (python3:*)
---
Read the schema of the database (spendly.db) and and create a new user that follows the schema.

## Table schema

The `users` table (from `spendly.db`):

```sql
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    TEXT DEFAULT (datetime('now'))
);
```

Do not insert `id` or `created_at`; let SQLite fill them in.

## Steps

1. Check existing emails so the new ones are unique:
   `sqlite3 spendly.db "SELECT email FROM users;"`
2. For each user to create, generate:
   - **name**: a realistic Indian full name (first and last name drawn from different regions, e.g. Priya Sharma, Arjun Iyer, Mohammed Farhan, Harpreet Kaur, Meera Nair, Rohan Deshmukh, Ananya Reddy, Vikram Chatterjee). Do not reuse a name already in the table.
   - **email**: lowercase, built from the name, on the domain `example.com` (e.g. `priya.sharma@example.com`). Add a number suffix if it already exists. Never use a real person's address.
   - **password_hash**: a werkzeug hash of a dummy password (default `demo123`, the same convention as `database/db.py`). Generate it with:
     ```
     python3 -c "from werkzeug.security import generate_password_hash as g; print(g('demo123', method='pbkdf2:sha256'))"
     ```
3. Insert the row(s). Use parameter-safe quoting; escape single quotes in names by doubling them:
   ```
   sqlite3 spendly.db "INSERT INTO users (name, email, password_hash) VALUES ('<name>', '<email>', '<hash>');"
   ```
   The hash contains `:` and `$`-free characters, but wrap it in single quotes as shown.
4. Verify:
   ```
   sqlite3 -header spendly.db "SELECT id, name, email, created_at FROM users ORDER BY id DESC LIMIT <count>;"
   ```

## Rules

- Only modify `spendly.db`. Do not change any other file, including `database/db.py`, the schema, or other commands.
- Do not insert into the `expenses` table unless the user asks.
- If `werkzeug` is not installed, tell the user and stop rather than inserting a plaintext or invalid password.
- Report the created users (id, name, email, and the dummy password used) when done.
