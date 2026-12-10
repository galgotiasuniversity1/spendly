# Spec: Delete Expense

## Overview

Step 09 lets signed-in Spendly users permanently remove an expense from their profile. The Delete link opens a confirmation page with the saved expense details so users can verify the entry before removing it. After confirmation, the profile reflects the removal in its transaction list, spending totals, and category breakdown.

## Depends on

- Steps 01–03 provide the SQLite schema, user accounts, authenticated sessions, and form tokens.
- Steps 04–06 provide the profile, user-scoped spending queries, and date filter.
- Steps 07 and 08 provide saved expenses, transaction IDs in the profile table, and an ownership-scoped expense lookup.

## Routes

- `GET /expenses/<int:id>/delete` — Replace the placeholder with a read-only confirmation page for the signed-in user's expense — logged-in.
- `POST /expenses/<int:id>/delete` — Validate the form token, delete the signed-in user's expense, and redirect to the profile — logged-in.

## Database changes

No database changes

Delete the matching row from the existing `expenses` table.

## Templates

- **Create:** `templates/delete_expense.html` shows the amount in rupees, category, date, and description when present. Include a Delete expense submit button and a Cancel link to the profile. Reuse the shared layout and existing form styles.
- **Modify:** `templates/profile.html` adds a keyboard-accessible Delete link alongside Edit for each transaction.

## Files to change

- `app.py` implements the confirmation and deletion flow.
- `database/queries.py` adds a transactional deletion helper scoped to the expense and its owner.
- `templates/profile.html` links each transaction to its confirmation page.

## Files to create

- `templates/delete_expense.html` renders the confirmation details and form.
- `tests/test_delete_expense.py` verifies the flow using Flask's test client and temporary SQLite.

## New dependencies

No new dependencies

## Rules for implementation

- No SQLAlchemy or ORMs. Use SQLite through `get_db()`.
- Parameterised queries only.
- Passwords hashed with Werkzeug.
- Use CSS variables. Never hardcode hex values.
- All templates extend `base.html`. Use `url_for()` for links, form actions, and redirects.
- Resolve the user from the session on both methods. Redirect guests to sign-in and clear stale sessions before redirecting. Use HTTP 302 for GET and HTTP 303 for POST.
- On GET, reuse the existing expense lookup scoped to the URL ID and authenticated user ID. Render the confirmation without changing stored data.
- On POST, validate the existing session-bound CSRF token before deleting. Return HTTP 400 for a missing or invalid token.
- Scope the DELETE statement to both the URL expense ID and the authenticated user ID. Use the affected row count to determine success. Return the same HTTP 404 for missing expenses, expenses owned by another user, and expenses already removed after confirmation was opened.
- Commit the deletion before returning HTTP 303 to the unfiltered profile. Cancel also returns to the unfiltered profile.

## Definition of done

- [ ] Follow Delete from a profile transaction. Verify the confirmation displays the selected expense and leaves the transaction intact. Cancel returns to the profile with the expense still present.
- [ ] Confirm deletion and verify the HTTP 303 redirect opens the profile. The deleted expense is gone after reload. The transaction count, total spent, and category breakdown reflect the deletion, while other expenses remain.
- [ ] Filter the profile to the deleted expense's date and verify it stays absent. Deleting the last matching expense produces the existing empty states.
- [ ] Verify guest and stale-session requests redirect to sign-in on both methods. Verify signed-in POST requests with missing or invalid form tokens return HTTP 400 and leave the expense intact.
- [ ] Verify signed-in GET and valid-token POST requests for missing or foreign-owned expenses return HTTP 404. Verify the other user's expense remains intact and repeating a successful deletion returns HTTP 404.
- [ ] Verify the links and confirmation work by keyboard at narrow and wide viewport sizes, and run `python -m pytest`.
