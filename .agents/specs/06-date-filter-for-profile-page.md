# Spec: Date Filter for Profile Page

## Overview
Step 06 lets signed-in users choose a date range on their Spendly profile so they can review spending for a specific period. The same range applies to the summary, recent transactions, and category breakdown. Opening the profile without a range shows all-time spending.

## Depends on
- Step 01 provides SQLite and the expense date column.
- Steps 02 and 03 provide user accounts and authenticated sessions.
- Steps 04 and 05 provide the profile layout and live, user-scoped expense queries.

## Routes
No new routes

The existing logged-in `GET /profile` accepts optional `start_date` and `end_date` query parameters.

## Database changes
No database changes

Use the existing `expenses.date` column, which stores expense dates as ISO calendar dates.

## Templates
- **Create:** None.
- **Modify:** `templates/profile.html` adds a GET form with labeled Start date and End date controls, an Apply button, a Clear link, inline validation feedback, and empty states for a valid range with no matches.

## Files to change
- `app.py` validates the dates after checking the session and passes the filter state to the template and expense queries.
- `database/queries.py` adds optional date bounds to the three expense query helpers.
- `templates/profile.html` renders the date controls, validation feedback, and empty states.
- `static/css/profile.css` styles the filter controls for narrow and wide screens.

## Files to create
- `tests/test_profile_date_filter.py` covers profile requests with Flask's test client and a temporary SQLite database.

## New dependencies
No new dependencies

## Rules for implementation
- No SQLAlchemy or ORMs. Use SQLite via `get_db()`.
- Parameterised queries only.
- Passwords hashed with Werkzeug.
- Use CSS variables. Never hardcode hex values.
- All templates extend `base.html`.
- Treat missing or blank date fields as open bounds. Validate nonblank values as real calendar dates in `YYYY-MM-DD` format. Include both boundary dates and accept identical start and end dates.
- Return HTTP 400 with an inline error for invalid dates or a start date after the end date. Retain valid submitted date values for correction and omit spending results on invalid requests.
- Use `url_for('profile')` for the GET form and the Clear link. Keep applied dates in the URL and in the controls.
- Scope all expense queries to the signed-in user. Apply the same bounds to the summary, including top category, to the recent transactions, and to the category totals and percentage denominator.
- Filter before selecting the latest ten matching transactions. Preserve newest-first ordering with descending ID as the tie-breaker. Calculate summary and category totals across the full matching set.
- For a valid range with no matches, show ₹0.00 total spent, zero transactions, the existing top-category placeholder, and range-specific empty messages for the transaction list and category breakdown.

## Definition of done
- [ ] Guests who open the profile with or without date parameters are redirected to sign-in.
- [ ] Opening the profile without dates or clicking Clear restores all-time results and clears both controls.
- [ ] Applying a valid range retains the dates in the URL and controls after reload. The summary, recent transactions, top category, and category percentages reflect only the signed-in user's matching expenses.
- [ ] Expenses on either boundary are included. A same-day range and either open-ended range return the expected results.
- [ ] When more than ten expenses match, only the newest ten appear in the table and all matching expenses contribute to the summary and category breakdown.
- [ ] Malformed or impossible dates and reversed ranges return HTTP 400 with a visible error. A valid range without matches shows zero totals and the range-specific empty messages.
- [ ] The filter is usable by keyboard, and its controls fit on narrow and wide screens.
- [ ] `python -m pytest` passes with date-filter coverage.
