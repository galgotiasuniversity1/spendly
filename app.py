import os
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal


from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db, init_db, seed_db
from database.queries import (
    insert_expense,
    get_expense,
    update_expense,
    delete_expense as remove_expense,
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "")
if not app.secret_key.strip() and __name__ == "__main__" and os.name == "nt":
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, "Environment"
        ) as user_environment:
            key, _ = winreg.QueryValueEx(user_environment, "SECRET_KEY")
            if isinstance(key, str):
                app.secret_key = key
    except FileNotFoundError:
        pass

if not app.secret_key.strip():
    raise RuntimeError(
        "Set the SECRET_KEY environment variable before starting Spendly."
    )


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
        return redirect(
            url_for("profile"), code=303 if request.method == "POST" else 302
        )

    if request.method != "POST":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def form_error(message, status=400):
        return (
            render_template("register.html", name=name, email=email, error=message),
            status,
        )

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
        return (
            render_template(
                "login.html",
                email=email,
                error="Enter your email address and password.",
            ),
            400,
        )

    with closing(get_db()) as connection:
        user = connection.execute(
            "SELECT id, password_hash FROM users WHERE email = ? COLLATE NOCASE",
            (email,),
        ).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return (
            render_template(
                "login.html", email=email, error="Incorrect email address or password."
            ),
            401,
        )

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


def category_slug(category):
    slug = category.lower()
    return slug if slug in {"food", "transport", "shopping"} else "other"


def parse_iso_date(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError
    return date.fromisoformat(value).isoformat()


def profile_date_filter():
    bounds = {}
    errors = {}
    for field, label in (("start_date", "start"), ("end_date", "end")):
        value = request.args.get(field, "")
        bounds[field] = None
        if value:
            try:
                bounds[field] = parse_iso_date(value)
            except ValueError:
                errors[field] = f"Enter a valid {label} date in YYYY-MM-DD format."

    start, end = bounds["start_date"], bounds["end_date"]
    if start and end and start > end:
        errors["end_date"] = "End date must be on or after start date."
    return bounds, errors


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    profile_user = get_user_by_id(user_id)
    if profile_user is None:
        session.clear()
        return redirect(url_for("login"))

    names = profile_user["name"].split()
    initials = names[0][0] if names else ""
    if len(names) > 1:
        initials += names[-1][0]
    profile_user["initials"] = initials.upper()
    bounds, errors = profile_date_filter()
    filter_context = {
        "date_bounds": bounds,
        "date_errors": errors,
        "date_filter_active": any(bounds.values()),
    }
    if errors:
        return (
            render_template(
                "profile.html", profile_user=profile_user, **filter_context
            ),
            400,
        )

    summary = get_summary_stats(user_id, **bounds)
    transactions = [
        {
            **transaction,
            "date": datetime.fromisoformat(transaction["date"]).strftime("%d %b %Y"),
            "description": transaction["description"] or "—",
            "category_slug": category_slug(transaction["category"]),
        }
        for transaction in get_recent_transactions(user_id, **bounds)
    ]
    category_totals = [
        {
            "category": item["name"],
            "category_slug": category_slug(item["name"]),
            "amount": item["amount"],
            "pct": item["pct"],
        }
        for item in get_category_breakdown(user_id, **bounds)
    ]
    return render_template(
        "profile.html",
        profile_user=profile_user,
        summary=summary,
        transactions=transactions,
        category_totals=category_totals,
        **filter_context,
    )


# ------------------------------------------------------------------ #
# Analytics                                                           #
# ------------------------------------------------------------------ #


@app.route("/analytics")
def analytics():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    profile_user = get_user_by_id(user_id)
    if profile_user is None:
        session.clear()
        return redirect(url_for("login"))

    return render_template("analytics.html", profile_user=profile_user)


# ------------------------------------------------------------------ #
# Placeholder expense routes                                         #
# ------------------------------------------------------------------ #

EXPENSE_CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)
MAX_EXPENSE_AMOUNT = Decimal("999999999.99")
MAX_EXPENSE_DESCRIPTION_LENGTH = 500


def expense_amount(value):
    value = value.strip()
    if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]{1,2})?|\.[0-9]{1,2})", value):
        return None
    decimal_amount = Decimal(value)
    if not 0 < decimal_amount <= MAX_EXPENSE_AMOUNT:
        return None
    amount = float(decimal_amount)
    if Decimal(f"{amount:.2f}") == decimal_amount:
        return amount
    return None


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    submitted = request.method == "POST"
    user_id = session.get("user_id")
    profile_user = get_user_by_id(user_id) if user_id else None
    if profile_user is None:
        if "user_id" in session:
            session.clear()
        return redirect(url_for("login"), code=303 if submitted else 302)

    values = {
        "amount": "",
        "category": "",
        "date": date.today().isoformat(),
        "description": "",
    }
    errors = {}
    if submitted:
        validate_auth_csrf_token()
        values, errors, fields = expense_submission()
        if not errors:
            insert_expense(user_id, *fields)
            return redirect(url_for("profile"), code=303)

    return render_expense_form(
        profile_user, values, errors, "Add expense", url_for("add_expense")
    )


def expense_submission():
    values = {
        field: request.form.get(field, "")
        for field in ("amount", "category", "date", "description")
    }
    errors = {}
    expense_date = None
    amount = expense_amount(values["amount"])
    if amount is None:
        errors["amount"] = (
            f"Enter an amount from ₹0.01 to ₹{MAX_EXPENSE_AMOUNT:,.2f} "
            "with up to two decimal places."
        )
    if values["category"] not in EXPENSE_CATEGORIES:
        errors["category"] = "Choose an expense category."
    try:
        expense_date = parse_iso_date(values["date"])
    except ValueError:
        errors["date"] = "Enter a valid date in YYYY-MM-DD format."
    if len(values["description"]) > MAX_EXPENSE_DESCRIPTION_LENGTH:
        errors["description"] = (
            f"Use {MAX_EXPENSE_DESCRIPTION_LENGTH} characters or fewer."
        )

    fields = (
        amount,
        values["category"],
        expense_date,
        values["description"].strip() or None,
    )
    return values, errors, fields


def render_expense_form(profile_user, values, errors, heading, form_action):
    return render_template(
        "add_expense.html",
        profile_user=profile_user,
        categories=EXPENSE_CATEGORIES,
        values=values,
        errors=errors,
        description_maxlength=MAX_EXPENSE_DESCRIPTION_LENGTH,
        heading=heading,
        form_action=form_action,
    ), (400 if errors else 200)


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    submitted = request.method == "POST"
    user_id = session.get("user_id")
    profile_user = get_user_by_id(user_id) if user_id else None
    if profile_user is None:
        if "user_id" in session:
            session.clear()
        return redirect(url_for("login"), code=303 if submitted else 302)

    expense = get_expense(id, user_id)
    if expense is None:
        abort(404)

    if submitted:
        validate_auth_csrf_token()
        values, errors, fields = expense_submission()
        if not errors:
            if not update_expense(id, user_id, *fields):
                abort(404)
            return redirect(url_for("profile"), code=303)
    else:
        values = {
            **expense,
            "amount": f"{expense['amount']:.2f}",
            "description": expense["description"] or "",
        }
        errors = {}

    return render_expense_form(
        profile_user,
        values,
        errors,
        "Edit expense",
        url_for("edit_expense", id=id),
    )


@app.route("/expenses/<int:id>/delete", methods=["GET", "POST"])
def delete_expense(id):
    submitted = request.method == "POST"
    user_id = session.get("user_id")
    profile_user = get_user_by_id(user_id) if user_id else None
    if profile_user is None:
        if "user_id" in session:
            session.clear()
        return redirect(url_for("login"), code=303 if submitted else 302)

    if submitted:
        validate_auth_csrf_token()
        if not remove_expense(id, user_id):
            abort(404)
        return redirect(url_for("profile"), code=303)

    expense = get_expense(id, user_id)
    if expense is None:
        abort(404)
    return render_template(
        "delete_expense.html", expense=expense, expense_id=id, profile_user=profile_user
    )


if __name__ == "__main__":
    app.run(debug=True, port=5001)
