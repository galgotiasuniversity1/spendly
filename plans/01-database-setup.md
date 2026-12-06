# Spendly SQLite database setup

## Implementation

- Use the git-ignored `expense_tracker.db` in the project root. Have `get_db()` return a fresh SQLite connection with named row access and foreign keys enabled. The caller owns the connection.
- Create the `users` and `expenses` tables in a transaction, using the schema in `specs/database-setup.md` and `CREATE TABLE IF NOT EXISTS`. Create `users` first.
- Seed the demo user and eight expenses in one `BEGIN IMMEDIATE` transaction. Skip seeding if any user exists. Hash the demo password with Werkzeug, bind data using SQL parameters, and link each expense to the inserted user. Roll back on failure and close connections owned by setup or seeding.
- Use all seven specified categories, with Food appearing twice. Use days 1, 5, 9, 13, 17, 21, 25, and the final day of the current local month. Store the dates in ISO format.
- Call initialization and seeding in a Flask app context at module startup. Preserve the existing routes, development settings, and dependencies.

## Verification

- Use temporary SQLite files in `tests/test_database_setup.py` as required by the repository testing guidelines.
- Check repeated initialization, named row access, timestamp defaults, unique emails, and foreign key enforcement.
- Check the demo password hash, the eight expenses and their dates and categories, concurrent and repeated seeding, skipping an existing user, and rollback on an expense insert failure.
- Check database creation on app import and a successful landing-page response. Run `python -m pytest`.
