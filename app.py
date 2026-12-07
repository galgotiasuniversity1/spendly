import os
import re
import secrets
import sqlite3
from contextlib import closing


from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db, init_db, seed_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "")
if not app.secret_key.strip() and __name__ == "__main__" and os.name == "nt":
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as user_environment:
            key, _ = winreg.QueryValueEx(user_environment, "SECRET_KEY")
            if isinstance(key, str):
                app.secret_key = key
    except FileNotFoundError:
        pass

if not app.secret_key.strip():
    raise RuntimeError("Set the SECRET_KEY environment variable before starting Spendly.")


def auth_csrf_token():
    if "auth_csrf_token" not in session:
        session["auth_csrf_token"] = secrets.token_urlsafe()
    return session["auth_csrf_token"]


def validate_auth_csrf_token():
    expected = session.get("auth_csrf_token")
    submitted = request.form.get("csrf_token", "").encode("utf-8")
    if not expected or not secrets.compare_digest(expected.encode("ascii"), submitted):
        abort(400, "Invalid form token. Reload the page and try again.")


app.jinja_env.globals["auth_csrf_token"] = auth_csrf_token

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("profile"), code=303 if request.method == "POST" else 302)

    if request.method != "POST":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def form_error(message, status=400):
        return render_template("register.html", name=name, email=email, error=message), status

    if not all((name, email, password)):
        return form_error("Enter your name, email address, and password.")
    if not re.fullmatch(
        r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9]+(?:[a-z0-9-]*[a-z0-9])?"
        r"(?:\.[a-z0-9]+(?:[a-z0-9-]*[a-z0-9])?)+",
        email,
    ):
        return form_error("Enter a valid email address.")
    if len(password) < 8:
        return form_error("Use at least 8 characters for your password.")

    duplicate_message = "An account already uses this email address. Sign in below."
    password_hash = generate_password_hash(password)
    try:
        with closing(get_db()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            if connection.execute(
                "SELECT 1 FROM users WHERE email = ? COLLATE NOCASE", (email,)
            ).fetchone():
                return form_error(duplicate_message, 409)
            connection.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, password_hash),
            )
    except sqlite3.IntegrityError as error:
        if str(error) != "UNIQUE constraint failed: users.email":
            raise
        return form_error(duplicate_message, 409)

    return redirect(url_for("login"), code=303)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method != "POST":
        if "user_id" in session:
            return redirect(url_for("profile"))
        return render_template("login.html")

    validate_auth_csrf_token()
    if "user_id" in session:
        return redirect(url_for("profile"), code=303)

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not email or not password:
        return render_template(
            "login.html", email=email, error="Enter your email address and password."
        ), 400

    with closing(get_db()) as connection:
        user = connection.execute(
            "SELECT id, password_hash FROM users WHERE email = ? COLLATE NOCASE", (email,)
        ).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return render_template(
            "login.html", email=email, error="Incorrect email address or password."
        ), 401

    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("profile"), code=303)


@app.post("/logout")
def logout():
    if "user_id" not in session:
        return redirect(url_for("login"), code=303)
    validate_auth_csrf_token()
    session.clear()
    return redirect(url_for("landing"), code=303)


# ------------------------------------------------------------------ #
# Profile                                                            #
# ------------------------------------------------------------------ #

@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    profile_user = {
        "initials": "AM",
        "name": "Asha Mehta",
        "email": "asha@example.com",
        "member_since": "12 Jan 2026",
    }
    summary = {"total_spent": 2400, "transaction_count": 4, "top_category": "Food"}
    transactions = [
        {"date": "18 Nov 2026", "description": "Groceries", "category": "Food",
         "category_slug": "food", "amount": 1200},
        {"date": "16 Nov 2026", "description": "Metro top-up", "category": "Transport",
         "category_slug": "transport", "amount": 600},
        {"date": "14 Nov 2026", "description": "Stationery", "category": "Shopping",
         "category_slug": "shopping", "amount": 450},
        {"date": "12 Nov 2026", "description": "Coffee", "category": "Food",
         "category_slug": "food", "amount": 150},
    ]
    category_totals = [
        {"category": "Food", "category_slug": "food", "amount": 1350},
        {"category": "Transport", "category_slug": "transport", "amount": 600},
        {"category": "Shopping", "category_slug": "shopping", "amount": 450},
    ]
    return render_template(
        "profile.html", profile_user=profile_user, summary=summary,
        transactions=transactions, category_totals=category_totals,
    )


# ------------------------------------------------------------------ #
# Placeholder expense routes                                         #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
