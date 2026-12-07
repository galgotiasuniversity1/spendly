# Spec: Registration

## Overview

Step 02 lets visitors create a Spendly account through the existing registration form. A successful submission creates a user in SQLite and redirects to the sign-in page. The sign-in flow belongs to Step 03.

## Depends on

Step 01 database setup provides the `users` table, its unique email constraint, and the `get_db()` connection helper.

## Routes

- `POST /register` — Validate and submit the registration form, then redirect to `GET /login` on success — public.

The existing public `GET /register` continues to display the form.

## Database changes

No database changes

Use the existing `name`, `email`, and `password_hash` columns. SQLite supplies `id` and `created_at`.

## Templates

- **Create:** None.
- **Modify:** `templates/register.html` to use `url_for('register')` as the form action, display validation errors, and repopulate the name and email fields after an error. Keep the password field empty on redisplay and add an eight-character minimum to the form.

## Files to change

- `app.py` to add registration submission, validation, user creation, and the success redirect to the existing handler.
- `templates/register.html` to update the form and error handling.

## Files to create

- `tests/test_registration.py` for Flask test client checks backed by a temporary SQLite database.

## New dependencies

No new dependencies

## Rules for implementation

- No SQLAlchemy or ORMs.
- Parameterised queries only.
- Passwords hashed with Werkzeug's `generate_password_hash()`.
- Use CSS variables. Never hardcode hex values.
- All templates extend `base.html`.
- Trim the name and email, lowercase the email, and validate required fields, email format, and the eight-character password minimum on the server. Preserve the password exactly as submitted when hashing it.
- Reuse `get_db()` and commit registration in one transaction. Compare against existing emails case-insensitively and handle the SQLite unique constraint if a duplicate reaches the insert. Return a form error for duplicate email.
- Use `url_for()` for internal links and redirects. Leave session creation to the sign-in flow.

## Definition of done

- [ ] Opening `GET /register` displays the name, email, and password fields.
- [ ] Submitting valid details creates exactly one user with a trimmed name, normalized email, and a hash that verifies the submitted password. The response redirects to `GET /login`.
- [ ] Submitting missing fields, a malformed email, or a password shorter than eight characters shows an error and creates no user.
- [ ] Submitting an existing email, including a case variant, shows a duplicate-email error and creates no user.
- [ ] After an invalid submission, the form retains the name and email and leaves the password field empty.
- [ ] `python -m pytest` passes with registration tests covering these behaviors.
