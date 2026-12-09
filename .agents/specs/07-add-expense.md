# Spec: Add Expense

## Overview

Step 07 lets a signed-in user record an expense from their profile. The form captures the amount in rupees, category, date, and an optional description. After saving, the user returns to their profile, where the existing transaction list, spending totals, and date filter reflect the new entry.

## Depends on

- Step 01 provides the SQLite expenses table and the `get_db()` connection helper.
- Steps 02 and 03 provide registered accounts, signed-in sessions, and session-bound form tokens.
- Steps 04 and 05 provide the profile and its user-scoped spending queries. Step 06 provides the date filter used to verify a dated expense.

## Routes

- `GET /expenses/add` — Replace the existing placeholder with the expense form — logged-in.
- `POST /expenses/add` — Validate the submission, save one expense, and redirect to the profile — logged-in.

## Database changes

No database changes

Insert into the existing `expenses` columns `user_id`, `amount`, `category`, `date`, and `description`. SQLite supplies `id` and `created_at`.

## Templates

- **Create:** `templates/add_expense.html` with labeled controls, field errors, a Save expense button, and a Cancel link back to the profile.
- **Modify:** `templates/profile.html` to include an Add expense link that is also visible when the user has no transactions.

## Files to change

- `app.py` handles access, form defaults, validation, and the redirect.
- `database/queries.py` adds a write helper that inserts one expense in a transaction and closes the connection.
- `templates/profile.html` links to the form using the existing `add_expense` endpoint.

## Files to create

- `templates/add_expense.html` renders the form using the shared layout and existing form styles.
- `tests/test_add_expense.py` exercises the form, persistence, and profile integration using Flask's test client and a temporary SQLite database.

## New dependencies

No new dependencies

## Rules for implementation

- No SQLAlchemy or ORMs. Use SQLite through `get_db()`.
- Parameterised queries only.
- Passwords hashed with Werkzeug.
- Use CSS variables. Never hardcode hex values.
- All templates extend `base.html`. Use `url_for()` for links, form actions, and redirects.
- Resolve the user from the session on both methods. Redirect guests to sign-in and clear a stale session if its user no longer exists. Take ownership exclusively from the authenticated session.
- Reuse `auth_csrf_token()` and `validate_auth_csrf_token()` for the form. Validate the token before inserting.
- Require a positive rupee amount with at most two decimal places. Validate the decimal input on the server before storing it in the existing REAL column. Reject non-finite values and amounts that cannot retain their paise value on storage.
- Offer the seven seeded categories (Food, Transport, Bills, Health, Entertainment, Shopping, Other). Require a selection and validate it against the same options on POST.
- Default the date to today on GET. Require a real calendar date in `YYYY-MM-DD` format on POST. Trim the optional description and store a blank description as NULL.
- On a field error, return HTTP 400 with an explanation beside the affected control and retain entered values for correction. On success, commit once and issue a 303 redirect to the unfiltered profile.

## Definition of done

- [ ] From an empty profile, follow Add expense and see the labeled form with today's date. Cancel returns to the profile with the transaction count still at zero.
- [ ] On the first save, submit ₹125.50 for Food with today's date and the description Lunch. The redirect opens the profile showing Lunch, one transaction, and ₹125.50 in both total spent and Food spending. Reloading keeps the count at one.
- [ ] Save a second expense for a different date with a blank description. Filtering the profile to that date shows just the second expense, with the existing description placeholder.
- [ ] Submit blank, zero, negative, or over-precision amounts, a missing or unknown category, or an impossible date. Each submission returns HTTP 400 with a visible field error, retains the other valid entries, and leaves the transaction count unchanged.
- [ ] Guest and stale-session requests to either method redirect to sign-in. A signed-in POST with a missing or invalid form token returns HTTP 400 and creates no expense.
- [ ] Submit an expense while signed in as one user, including a different user ID in the form data. Only the signed-in user's profile shows the expense and increased totals.
- [ ] The form can be completed by keyboard at narrow and wide viewport sizes, and `python -m pytest` passes with the new expense tests.
