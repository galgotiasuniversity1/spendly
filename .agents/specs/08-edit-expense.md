# Spec: Edit Expense

## Overview

Step 08 lets signed-in Spendly users correct the amount, category, date, or description of an expense from their profile. The edit form opens with the saved values, and after saving, the profile reflects the changes in the transaction list, spending totals, and date-filtered results.

## Depends on

- Steps 01–03 provide the SQLite schema, user accounts, authenticated sessions, and form tokens.
- Steps 04–06 provide the profile, user-scoped spending queries, and date filter.
- Step 07 provides the expense form, validation rules, and stored expenses.

## Routes

- `GET /expenses/<int:id>/edit` — Replace the placeholder with a form prefilled from the signed-in user's expense — logged-in.
- `POST /expenses/<int:id>/edit` — Validate and update the signed-in user's expense, then redirect to the profile — logged-in.

## Database changes

No database changes

Use the existing `expenses` columns. Update only `amount`, `category`, `date`, and `description`.

## Templates

- **Create:** None.
- **Modify:** `templates/add_expense.html` to serve both forms with the appropriate title, heading, and form action using the existing controls and error styles. Keep Cancel linked to the profile.
- **Modify:** `templates/profile.html` to add a keyboard-accessible Edit link to each transaction row and adjust the empty-state column span.

## Files to change

- `app.py` handles the edit form, authentication, CSRF, validation, and redirect. Share field validation with Add Expense.
- `database/queries.py` includes the expense ID in recent transactions and adds user-scoped lookup and update helpers.
- `templates/add_expense.html` and `templates/profile.html` implement the form and transaction links.

## Files to create

- `tests/test_edit_expense.py` covers the edit flow using Flask's test client and a temporary SQLite database.

## New dependencies

No new dependencies

## Rules for implementation

- No SQLAlchemy or ORMs. Use SQLite through `get_db()`.
- Parameterised queries only.
- Passwords hashed with Werkzeug.
- Use CSS variables. Never hardcode hex values.
- All templates extend `base.html`. Use `url_for()` for links, form actions, and redirects.
- Resolve the user from the session on both methods. Redirect guests to sign-in and clear stale sessions before redirecting.
- Scope both lookup and update to the URL expense ID and authenticated user ID. Return the same HTTP 404 for a missing expense and an expense owned by another user. Validate the existing session-bound CSRF token before accepting a POST. If the scoped update matches no row, return HTTP 404.
- Prefill the amount with two decimal places and no grouping separators, select the stored category, use the stored ISO date, and show a blank field for a NULL description.
- Apply the existing Add Expense rules to both forms. Accept ₹0.01 through ₹999,999,999.99 with at most two decimal places, require a supported category and real ISO calendar date, and enforce the 500-character description limit. Trim the description and store a blank description as NULL.
- Return HTTP 400 with field-level errors and retain submitted values for correction. On success, commit the update once and return HTTP 303 to the unfiltered profile.

## Definition of done

- [ ] Follow Edit from a profile transaction and verify the form shows that expense's saved values. Cancel returns to the profile with the expense unchanged.
- [ ] Save changes to all four fields and verify the profile reflects the new amount, category, date, and description. Reload and verify the changes persist, the expense ID and creation timestamp stay the same, and the transaction count stays the same.
- [ ] Move an expense to a different date and verify that filtering to the old date excludes it and filtering to the new date includes it. Clear the description and verify the profile shows its existing placeholder.
- [ ] Submit invalid amounts, an unknown category, an impossible date, and an overlong description. Verify HTTP 400, visible field errors, retained valid values, and unchanged stored values.
- [ ] Verify guest and stale-session GET and POST requests redirect to sign-in. Verify a signed-in POST with a missing or invalid token returns HTTP 400 and leaves the expense unchanged.
- [ ] While signed in, verify GET and valid-token POST requests for another user's expense and a missing expense both return HTTP 404. Verify the other user's expense stays unchanged.
- [ ] Verify the Edit links and form work by keyboard at narrow and wide viewport sizes and `python -m pytest` passes.
