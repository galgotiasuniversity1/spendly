---
name: spendly-ui-designer
description: Design or restyle Spendly UI (pages, forms, tables, cards, empty states, small components) so it matches the app's existing warm-paper, forest-green look. Manual-only - run it with /spendly-ui-designer.
disable-model-invocation: true
---

# Spendly UI Designer

Spendly is a personal expense tracker: Flask, server-rendered Jinja2, vanilla CSS, a little vanilla JS, amounts in rupees (₹). The goal of this skill is that anything you add looks like it was always part of the app. Spendly already has a distinctive look (warm off-white paper, a serif display font, one deep green accent). A generic "fintech dashboard" default - cool greys, indigo accents, Inter, a sidebar - would feel foreign next to the pages that exist, so match what is there rather than what is fashionable.

## Step 1: Read the app before designing anything

The CSS in the repo is the source of truth. The snapshot below is a convenience; if it disagrees with the files, the files win.

Read these first (they are short):
- `templates/base.html` - shared layout, top navbar, fonts, flash messages, the `head`/`content`/`scripts` blocks
- `static/css/style.css` - the `:root` design tokens at the top, plus buttons, auth/form styles, flash styles
- `static/css/profile.css` - the richest set of app components (cards, stat cards, table, category badges, filter pills)
- the template closest to what you are building (`profile.html` for dashboards and lists, `add_expense.html` for forms)

Skipping this step is the main way to produce UI that clashes, because class names and tokens here are specific to Spendly.

## The design language

**Tokens** (defined in `style.css`; use the variables, never paste the hex values):

| Purpose | Variable | Value |
|---|---|---|
| Text | `--ink`, `--ink-soft`, `--ink-muted`, `--ink-faint` | `#0f0f0f` down to `#a0a0a0` |
| Page / card background | `--paper`, `--paper-card` | `#f7f6f3`, `#ffffff` |
| Warm tint | `--paper-warm` | `#f0ede6` |
| Primary accent | `--accent`, `--accent-light` | `#1a472a`, `#e8f0eb` |
| Secondary accent (sparingly) | `--accent-2`, `--accent-2-light` | `#c17f24`, `#fdf3e3` |
| Destructive / error | `--danger`, `--danger-light` | `#c0392b`, `#fdecea` |
| Borders | `--border`, `--border-soft` | `#e4e1da`, `#eeebe4` |
| Radius | `--radius-sm`, `--radius-md`, `--radius-lg` | 6px, 12px, 20px (pills use 999px) |
| Fonts | `--font-display`, `--font-body` | DM Serif Display, DM Sans |
| Widths | `--max-width`, `--auth-width` | 1200px, 440px |

Category colours already exist as `--cat-food`, `--cat-transport`, `--cat-bills`, `--cat-health`, `--cat-entertainment`, `--cat-shopping`, `--cat-other` (each with a `-bg` variant) in `profile.css`. The category list is fixed: Food, Transport, Bills, Health, Entertainment, Shopping, Other. Reuse these tokens for anything category-coloured so a category looks the same everywhere.

**Spacing** is rem-based with no scale variables. Follow what the existing pages do: page padding about `3rem 2rem 5rem`, card padding `1.75rem` to `2rem`, gaps of `1rem` to `1.5rem` between cards, `1.25rem` between form fields. Pick from that set rather than inventing in-between values.

**Typography:** the serif (`--font-display`) is for page titles, section titles and big figures; DM Sans does everything else. Small metadata labels are uppercase, `0.7-0.72rem`, weight 600, letter-spacing about `0.07em`, colour `--ink-muted`. Always give money `font-variant-numeric: tabular-nums`, right-align amount columns, and prefix with `₹`.

**Surfaces:** white cards with a 1px `--border` outline, `--radius-md`, and at most `box-shadow: 0 2px 8px rgba(0,0,0,0.04)`. Borders carry most of the structure; a heavier shadow or a gradient is a decorative exception (the analytics "coming soon" page), not a pattern to copy into data screens.

## Components that already exist - reuse them

- **Card:** the shared treatment in `profile.css` (`.profile-section`, `.stat-card`, `.filter-bar`)
- **Buttons:** `.btn-primary` (ink fill, goes green on hover), `.btn-ghost`, `.btn-delete` (outlined danger), `.btn-submit` (full-width form submit)
- **Form page:** `.auth-section > .auth-container > .auth-card`, with `.auth-header`, `.auth-title`, `.auth-subtitle`; fields use `.form-group` + `.form-input` (plus `.form-select`, `.form-textarea`, `.field-optional` from `add_expense.css`); errors use `.auth-error`
- **Table:** `.tx-table-wrapper > .tx-table` with `.tx-date`, `.tx-desc`, `.tx-amount`; empty row `.tx-empty`
- **Badges and bars:** `.cat-badge.cat-badge--<category lowercased>`, `.cat-bar-track > .cat-bar.cat-bar--<category>`
- **Section header:** `.section-title` / `.section-title-row`
- **Filter pills:** `.filter-preset-btn` and `.filter-preset-btn--active`
- **Flash messages:** already rendered by `base.html`; flash from Flask rather than building a new alert

If a component you need is genuinely missing, build it from the same tokens and name it with a page or component prefix, the way the existing code does (`profile-`, `tx-`, `cat-`, `filter-`), so styles don't leak between pages.

## Project conventions (from CLAUDE.md) and why they matter

- **Extend `base.html`.** Page-specific CSS goes in its own file, `static/css/<page>.css`, linked from `{% block head %}` with `url_for('static', filename=...)`. No inline `<style>` tags. Each page loads the global `style.css` plus its own file, which is how the existing pages are organised.
- **Use `url_for()` for every internal link** so routes can change without breaking templates.
- **Vanilla JS only.** Put it in `static/js/main.js` or a `{% block scripts %}` block. No frameworks and no new pip/npm packages; the frontend is intentionally dependency-free.
- **Icons:** Spendly has no icon library. Use text, the existing `◈` brand glyph, or a small inline SVG with `stroke="currentColor"`. Don't add Lucide or any CDN script unless the user asks for it.
- **Modals:** there is no modal pattern yet (add and edit are full pages). If you need one, use the native `<dialog>` element with a few lines of vanilla JS, styled with the tokens above.
- **Stay in the frontend.** A design task means templates, CSS and small JS. If the UI needs data or a route that doesn't exist, name the variables the template expects and say what route is needed, but leave `app.py` and `database/db.py` to a separate task (DB logic lives only in `db.py`, routes only in `app.py`).

## Taste, briefly

- Restraint reads as quality here: one green accent, amber only for secondary emphasis, red only for destructive or error states, everything else neutral warm greys.
- Build hierarchy with the serif/sans contrast and small uppercase labels rather than colour or weight alone.
- Destructive actions stay visually quiet (outlined) and get a confirmation step.
- Forms: label above the input, optional fields marked with `.field-optional`, errors above the form in `.auth-error`. New interactive elements need a visible `:focus-visible` outline (the existing inputs only change border colour, which is easy to miss).
- Responsive: the existing breakpoints are 900px and 640px. Stack grids to one column, and keep tables inside an `overflow-x: auto` wrapper.
- `--ink-faint` on `--paper` is low contrast; use it for optional hints, never for information people need.
- If the user wants to change the look itself (new accent, new font), change the tokens in `:root` of `style.css` once instead of overriding them page by page.

## What to deliver

1. **Plan (2-5 bullets):** the sections of the page or component and any notable UX decision. State assumptions here in one line each instead of asking questions you can reasonably decide yourself. Ask only when the answer changes the output (for example, "page or modal?").
2. **Files:** each in its own labelled block - template, then CSS (a new `static/css/<page>.css`, or additions to an existing file), then JS only if needed. Include only new styles; don't restate global ones.
3. **Integration note (1-3 lines):** which route renders it, what variables the template expects, and any link to add in `base.html`'s navbar.

When you are working inside the repo, write the files directly instead of pasting code into chat. If you can run the app (`python app.py`, port 5001), load the page at desktop width and around 375px before calling it done; if you can't, say you haven't checked it visually.