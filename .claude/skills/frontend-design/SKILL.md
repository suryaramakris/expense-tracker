---
name: frontend-design
description: Plan, design and build web pages for Spendly, this Flask expense tracker, producing a distinctive design and working code that match the app's existing look. Use this skill whenever the user asks to create, add, redesign, restyle, modernize or polish a page, screen, form, dashboard or section in this project, including the profile, add-expense and edit-expense pages. Use it even for casual requests such as "make the login look better", "this page feels dull" or "build step 7", when the result is something people see in the browser. Not for work that only touches the database, routes, tests or logic and leaves the interface unchanged.
---

# Spendly frontend design

Build pages that look like the best version of Spendly: clearly part of the same app, with one good idea of their own. There are two ways to fail. A page that ignores the existing style looks bolted on, and a page that only stacks white cards adds nothing. Learn the system, then spend your creativity where it counts.

## 1. Learn the context

- Read `references/design-system.md` for tokens, components, conventions and known gaps.
- Read `static/css/style.css`, `templates/base.html` and the template closest to the request, because the code may have moved on since that file was written.
- Check `.claude/specs/` and `.claude/plans/` for this page. What they decide about content, behavior and scope is settled, so follow it. Visual choices they leave open are yours. If a design idea conflicts with them, raise it with the user instead of quietly overriding them.
- Look at the running app (step 5 has the command). Code doesn't show density or mood.

For a redesign, also list everything the page does now: links, form fields and their `name` attributes, error messages, element ids used by scripts, and text checked in `tests/`. Losing a feature is the most common way a redesign goes wrong.

## 2. Plan the page

Share a short plan with the user before coding:

- **Purpose**: the one question the page answers, such as "Where did my money go this month?"
- **Hierarchy**: what is seen first, second and third. The first should answer the purpose without scrolling.
- **Layout**: a small text wireframe for desktop and phone.
- **Signature idea**: the one memorable element (step 3).
- **Reuse and new**: existing classes used, and new ones needed.
- **States**: empty, error, and very large or long values.

Then go on to the code, unless the user asked to approve the plan first. If something is ambiguous, choose the likeliest reading and say so.

## 3. Design with a point of view

Give the page **one signature idea** taken from its content, and keep everything around it quiet. Spendly already feels like a paper ledger, so ideas that build on ruled lines, columns, dates and running totals will look at home. For example:

- **Expense list**: entries grouped by day like a ledger, with the date in the margin and a day total on the rule.
- **Category breakdown**: one full-width bar divided by share of spending, which doubles as the key to the list below it.
- **Add expense**: the amount as a large open field that reads like writing a figure on a page, with the other fields small beneath it.

These show the kind of idea to aim for. Find the one that suits the page you're making.

Boldness should come from scale, contrast, composition and empty space, using the existing tokens. A very large amount in ink on paper is bolder than a new color. Add a token only when nothing existing works, and put it in `:root`.

These defaults make a page look generic or un-Spendly:

- a row of identical stat cards at the top, unless the spec calls for one; then vary their weight so the most important figure leads
- shadows, gradients, glass effects and glows
- every section in its own card, when a ruled line or some space would do
- an icon beside every heading
- everything centered, which suits the landing and sign-in pages but makes data hard to scan

When showing money:

- Right-align amounts in columns and use the figures font from `references/design-system.md`, so digits line up. DM Sans can't do this, even with `tabular-nums`.
- Every record is an expense, so ordinary amounts stay in ink. Keep `--danger` for real problems, such as errors and deletion.
- Don't rely on color alone to identify a category. Always show its name.
- Use a chart only when the shape of the data is the point. Simple bars in HTML and CSS are enough for most needs here.

Write plainly, in Spendly's calm and direct voice ("Track every rupee. Own your finances."). Buttons say what they do: "Add expense", not "Submit". Empty states tell the user what to do next.

Use motion only to explain a change, and keep it near the 0.2s used elsewhere.

## 4. Build it

Follow the page anatomy in `references/design-system.md`. Beyond that:

- **Data**: add query functions to `database/db.py` in the style of `get_user_by_email`: open with `get_db()`, use `?` placeholders, close in `finally`.
- **Routes**: replace the placeholder in `app.py` if there is one. Use `login_required` on personal pages, and take the user id only from `session["user_id"]`, so that nobody can view another person's expenses by changing a URL.
- **Forms**: on an error, render the page again with the message, the values the user typed, and a 4xx status, as `register()` does. Changes and deletions go through POST.
- **Escaping**: leave Jinja's autoescaping on. Descriptions and names are user input, so never mark them `|safe`.
- **Navigation**: link to the new page from wherever people will look for it.
- **Dependencies**: the front end has no build step, framework or libraries. Keep it that way unless the user agrees otherwise.
- **Tests**: for a new route, add `tests/test_<feature>.py` using the fixtures in `tests/conftest.py`.
- **Scope**: don't restyle other pages. Changing a shared class changes every page that uses it, so add a new class instead, unless the shared change was asked for.

A width that depends on data, such as a bar's length, is the one good use of an inline style: `style="width: {{ share }}%"`.

## 5. Check it

Run the tests with `venv/bin/python -m pytest`, then look at the page with throwaway data. This leaves the real `spendly.db` alone:

```bash
venv/bin/python .claude/skills/frontend-design/scripts/preview.py
```

It serves the app at http://localhost:5002 with three accounts, all using the password `demo123`: `demo@spendly.com` (a few expenses), `empty@spendly.com` (none) and `heavy@spendly.com` (300 expenses, long text, large amounts). Run it in the background, restart it after changing Python files, and stop it when finished.

Look at the page:

- at about 375px and 1280px wide, with no sideways scrolling
- with all three accounts, if it shows user data
- using only the keyboard, with focus always visible
- beside an existing page: does it belong to the same app?
- for its signature idea: is it obvious? If the page would look the same without it, strengthen it. If something else competes with it, remove that.

For a redesign, go through the list from step 1 and confirm that everything still works.

Fix what you find before reporting. If you couldn't run or view the page, say so plainly.

## 6. Report

Keep it brief: the design idea and why it suits the page, the files added or changed, any new tokens or shared classes, and what was and wasn't checked.
