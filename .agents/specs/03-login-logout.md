# Spec: Login and Logout

## Overview

Step 03 lets registered Spendly users sign in with their email and password, stay signed in across requests, and sign out from the shared navigation. Both actions return users to the landing page, where the navigation reflects their session.

## Depends on

- Step 01 provides the SQLite users table and get_db() connection helper.
- Step 02 provides registered accounts with Werkzeug password hashes and redirects users to sign-in after registration.

## Routes

- `POST /login` — Verify credentials, establish a session, and redirect to the landing page — public.
- `POST /logout` — Clear the session and redirect to the landing page — logged-in.

The existing public `GET /login` displays the form and redirects signed-in users to the landing page. Replace the placeholder `GET /logout` with the POST handler. An unauthenticated logout POST redirects to sign-in without changing session state.

## Database changes

No database changes

Use the existing users.id, users.email, and users.password_hash columns.

## Templates

- **Create:** None.
- **Modify:** `templates/login.html` to use url_for(), submit a CSRF token, and retain the email after a failed submission.
- **Modify:** `templates/base.html` to show a POST sign-out form with a CSRF token for signed-in users and the existing guest links for signed-out users.

## Files to change

- `app.py` to configure Flask sessions, handle credential verification and logout, and validate authentication form tokens.
- `templates/login.html` and `templates/base.html` for the form and navigation changes.

## Files to create

- `tests/test_login_logout.py` for Flask test client coverage backed by a temporary SQLite database.

## New dependencies

No new dependencies

## Rules for implementation

- No SQLAlchemy or ORMs.
- Parameterised queries only.
- Passwords hashed with Werkzeug. Verify existing hashes with check_password_hash().
- Use CSS variables. Never hardcode hex values.
- All templates extend base.html.
- Trim and lowercase the submitted email, then look up existing emails case-insensitively. Preserve the password exactly as submitted and use the same error message for an unknown email and an incorrect password. Retain only the email when redisplaying the form.
- Read the Flask signing key from the environment in deployed setups. Use a stable local development key configuration and an isolated test key. Keep key material out of version control.
- Validate a session-bound CSRF token before either authentication action changes state. On successful sign-in, clear the previous session and store the user's ID. On successful sign-out, clear the session.
- Use url_for() for form actions and redirect targets. Use a 303 redirect after successful POST requests.

## Definition of done

- [ ] A guest can open the sign-in form directly, from navigation, or after completing registration.
- [ ] A registered user can sign in with their password and an email that includes mixed case or surrounding whitespace. The landing page and subsequent requests show Sign out.
- [ ] Missing credentials, an unknown email, and an incorrect password keep the visitor signed out. An unknown email and an incorrect password show the same error. The form retains the email and leaves the password empty.
- [ ] A signed-in user who opens the sign-in page is redirected to the landing page.
- [ ] Submitting the navigation sign-out form redirects to the landing page, restores guest navigation, and leaves subsequent requests signed out.
- [ ] GET /logout and authentication POSTs with a missing or invalid CSRF token cannot change authentication state. An unauthenticated POST to /logout redirects to sign-in.
- [ ] python -m pytest passes with the new authentication tests.
