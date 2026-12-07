# Repository Guidelines

## Project Structure

Spendly is a Flask expense tracker. `app.py` defines the application and routes. `database/db.py` is the scaffold for SQLite connection, initialization, and seed helpers. The profile, logout, and expense routes are currently placeholders.

Pages in `templates/` extend the shared Jinja layout in `templates/base.html`. Shared styles live in `static/css/style.css`, and landing-page styles live in `static/css/landing.css`. `static/js/main.js` is loaded by the base layout, and the landing-page video modal currently uses a script in `templates/landing.html`.

## Local Development

Run these commands from the repository root.

- `python -m venv venv` creates a local virtual environment. On Windows, activate it with `.\venv\Scripts\Activate.ps1`.
- `python -m pip install -r requirements.txt` installs the pinned dependencies.
- Set `$env:SECRET_KEY` in PowerShell to a private random value before starting Flask. Reuse the same value across local restarts to keep sessions valid. Generate a value with `python -c "import secrets; print(secrets.token_hex(32))"` and keep it outside version control. Set `SECRET_KEY` in the deployment environment as well.
- `python app.py` starts Flask in debug mode at `http://127.0.0.1:5001`. The app serves templates and static assets directly, so there is no separate frontend build.

## Coding Style

Use four-space indentation in Python, Jinja templates, and CSS. Follow the existing `snake_case` naming for Python functions and route handlers, and use kebab-case CSS class names such as `nav-brand`. Use Jinja's `url_for()` for internal links and static URLs. Match the surrounding formatting. The repository has no configured formatter or linter.

## Testing

The requirements include pytest and pytest-flask. There are no tracked tests or coverage thresholds. Add tests for new behavior in `tests/test_<feature>.py` with descriptive `test_*` function names, and run them with `python -m pytest`. Use Flask's test client for route checks and a temporary SQLite database for database tests. For visual changes, open the affected pages locally and check the interactions you changed.

## Commits and Pull Requests

Follow recent commit subjects with a short area prefix and an imperative summary, for example `landing: add privacy policy page and route`. In pull requests, describe the change, report verification steps, link the issue when available, and include screenshots for visible changes. Keep local `.env` files and `expense_tracker.db` out of commits.
