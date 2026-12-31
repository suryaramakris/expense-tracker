# Spendly design system

A snapshot of the project's patterns. `static/css/style.css` is the source of truth; if it disagrees with this file, follow it.

## Contents
1. Character
2. Tokens
3. Type
4. Components to reuse
5. Page anatomy
6. Layout and breakpoints
7. Known gaps, and what to do about them
8. Data

## 1. Character

Spendly looks like a well-kept paper ledger: warm off-white paper, near-black ink, one deep green, serif headings. It is flat. Surfaces are separated by 1px borders and small shifts in background, not shadows (the video modal is the only element with one). Black is the action color, and buttons turn green on hover. Color is scarce, so where it appears it means something.

## 2. Tokens

| Purpose | Tokens |
|---|---|
| Text | `--ink`, `--ink-soft`, `--ink-muted`, `--ink-faint` |
| Surfaces | `--paper` (page), `--paper-warm` (bands), `--paper-card` (cards) |
| Lines | `--border`, `--border-soft` |
| Brand green | `--accent`, `--accent-light` |
| Ochre, secondary | `--accent-2`, `--accent-2-light` |
| Errors, overspend | `--danger`, `--danger-light` |
| Fonts | `--font-display` (DM Serif Display), `--font-body` (DM Sans) |
| Widths | `--max-width` 1200px, `--auth-width` 440px |
| Radii | `--radius-sm` 6px controls, `--radius-md` 12px cards, `--radius-lg` 20px |

Contrast on white and on `--paper`:

- Safe for text: `--ink`, `--ink-soft`, `--ink-muted`, `--accent`, `--danger`.
- Too light for normal text: `--accent-2` (about 3:1) and `--ink-faint` (about 2.5:1). Use ochre for shapes and large type. Keep faint for placeholders and decoration, or for text on the black footer.

The landing page hero hard-codes a few extra colors: sage `#4a9a77` and bar colors for food `#e5a443`, travel `#4a86d6` and bills `#7c6fd0`. They are illustration colors for a mock dashboard, not tokens. If a real page needs category colors, define `--cat-*` tokens in `:root` for all seven categories, starting from those three hues.

## 3. Type

- Page titles and section headings: `--font-display`, 2 to 2.5rem for page titles and about 1.25rem for card headings. Existing headings leave `font-weight` at the browser default, so do the same and new pages will match. (Only weight 400 is loaded, so that bold is synthesized by the browser. Changing it is a site-wide decision, not one for a single page.)
- Everything else: `--font-body`, weights 300 to 600.
- Amounts in a column: DM Sans digits have different widths, and the version loaded here ignores `tabular-nums` (measured: `1111` is less than half as wide as `0000`). Add `--font-figures: system-ui, sans-serif;` to `:root` if it isn't there, and use it with `font-variant-numeric: tabular-nums`. A single large amount standing alone looks better in `--font-body`.
- Common sizes: body 0.95 to 1rem, supporting text 0.9rem, labels and meta 0.85rem.
- The landing hero title is the exception: it uses the body font at weight 500. Don't copy that into app pages.

## 4. Components to reuse

| Class | Use |
|---|---|
| `.btn-primary`, `.btn-ghost` | Main and secondary actions |
| `.btn-submit` | Full-width submit button inside a form card |
| `.form-group`, `.form-input` | Label and field pairs |
| `.auth-error` | Error message above a form |
| `.auth-section`, `.auth-container`, `.auth-card`, `.auth-header` | Centered single-form page |
| `.legal-section`, `.legal-container`, `.legal-card` | Long-form reading page, 760px wide |
| `.video-modal`, `body.modal-open` | Modal pattern: `hidden` attribute, Escape and backdrop close, focus returned |

Card recipe: `--paper-card` background, `1px solid var(--border)`, `--radius-md`, 2rem padding, no shadow.

Symbols are Unicode glyphs (`◈` brand, `₹`, `◎`, `◷`) or inline SVG with `stroke="currentColor"`. There is no icon library.

## 5. Page anatomy

```html
{% extends "base.html" %}

{% block title %}Page name — Spendly{% endblock %}

{% block content %}
<section class="budgets-section">
    <div class="budgets-container">
        ...
    </div>
</section>
{% endblock %}
```

- `base.html` supplies the navbar, footer and `<main>`. Blocks: `title`, `head`, `content`, `scripts`.
- Class names are flat, hyphenated and prefixed by page or feature: `.legal-title`, `.auth-card`. No BEM, no utility classes.
- All CSS goes in `static/css/style.css`, in a section with the same comment banner as the others. Add it before the final "Responsive" section, with its own media queries at its end, as "Legal pages" does.
- JavaScript is plain, in an IIFE, using `var` and `getElementById`. Page-specific code goes in `{% block scripts %}`; shared code goes in `static/js/main.js`. Pages should work without it.
- Build links with `url_for`. In a new form, use `url_for` for the action too, though the two existing forms hard-code it.
- Indent with 4 spaces in HTML, CSS and JavaScript.

## 6. Layout and breakpoints

- Content is centered with a max width suited to its job: 440px for a single form, 760px for reading, about 960 to 1100px for data.
- Section padding is 3 to 5rem vertical and 2rem horizontal, dropping to 1rem horizontal at 600px.
- Styles are written desktop first with `max-width` queries. 600px is the main breakpoint; 900px and 700px are used for grids.
- There is no dark mode.

## 7. Known gaps, and what to do about them

- **Phone navigation.** At 600px and below, `.nav-links a:not(.nav-cta)` is hidden, so any new navbar link or icon disappears on phones. When adding one, make sure there is still a way to reach that page.
- **Focus.** `.form-input` removes the outline and only changes its border color, and links and buttons have no focus style. Give new interactive elements a visible one: `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }`, scoped to the new classes.
- **Error messages.** `.auth-error` has no `role="alert"`. Add it on new pages.
- **`.btn-ghost`** sets no `font-family` or `cursor`. On a `<button>`, add both.
- **Reduced motion.** Nothing handles it. If a page adds animation, include a `prefers-reduced-motion` query.

## 8. Data

SQLite through `database/db.py`, with no ORM:

- `users`: `id`, `name`, `email`, `password_hash`, `created_at`
- `expenses`: `id`, `user_id`, `amount` (REAL, always positive), `category`, `date` (`YYYY-MM-DD` text), `description` (may be NULL), `created_at`

Categories: Food, Transport, Bills, Health, Entertainment, Shopping, Other. They are plain text, not a table.

There is no income, budget, account or currency column. A design that needs one needs a schema change, so ask before adding it. Don't show invented figures.

Money is in rupees with Indian digit grouping (`₹12,34,567.89`) and dates read `05 Mar 2026`. Look in `app.py` for existing formatting helpers first. If there are none, add them there and pass finished strings to the template.
