import re
import runpy
from contextlib import closing
from datetime import date, timedelta
from html import unescape
from pathlib import Path

import pytest

from database import db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "add-expense-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "expenses.db")
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]
    app.config["TESTING"] = True
    return app.test_client()


def token(form):
    match = re.search(r'name="csrf_token" value="([^"]+)"', form)
    assert match, "Expected a CSRF token in the submitted form"
    return match[1]


def register_and_sign_in(client, email):
    assert client.post("/register", data={
        "name": "Expense Tester", "email": email, "password": "password123",
    }).status_code == 303
    assert client.post("/login", data={
        "email": email, "password": "password123",
        "csrf_token": token(client.get("/login").get_data(as_text=True)),
    }).status_code == 303
    with client.session_transaction() as session:
        return session["user_id"]


@pytest.fixture
def auth_client(client):
    register_and_sign_in(client, "owner@example.com")
    return client


def expense_form(response):
    form = re.search(
        r'<form\b[^>]*action="/expenses/add"[^>]*>(.*?)</form>',
        response.get_data(as_text=True),
        re.DOTALL,
    )
    assert form, "Expected a form that submits to /expenses/add"
    return form[0]


def expense_data(client):
    return {
        "csrf_token": token(expense_form(client.get("/expenses/add"))), "amount": "125.50",
        "category": "Food", "date": date.today().isoformat(), "description": " Lunch ",
    }


def saved_expenses():
    with closing(db.get_db()) as connection:
        return [dict(row) for row in connection.execute("""
            SELECT user_id, amount, category, date, description
            FROM expenses ORDER BY id
        """)]


def test_open_expense_form_from_empty_profile_and_cancel_without_saving(auth_client):
    before = saved_expenses()
    profile = auth_client.get("/profile").get_data(as_text=True)
    link = re.search(r'<a\b[^>]*href="(/expenses/add)"[^>]*>\s*Add expense\s*</a>', profile)
    assert link
    response = auth_client.get(link[1])
    assert response.status_code == 200
    form = expense_form(response)
    assert 'method="post"' in form.lower()
    for field in ("amount", "category", "date", "description"):
        control = re.search(rf'<(?:input|select|textarea)\b[^>]*name="{field}"[^>]*>', form)
        assert control, f"Expected a {field} control"
        field_id = re.search(r'\bid="([^"]+)"', control[0])
        assert field_id and re.search(rf'<label\b[^>]*for="{field_id[1]}"[^>]*>[^<]+</label>', form)
    assert re.search(rf'<input\b[^>]*name="date"[^>]*value="{date.today().isoformat()}"', form)
    options = set(re.findall(r'<option\b[^>]*value="([^"]+)"', form))
    assert options == {"Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"}
    assert re.search(r'<button\b[^>]*>\s*Save expense\s*</button>', form)
    cancel = re.search(
        r'<a\b[^>]*href="(/profile)"[^>]*>\s*Cancel\s*</a>',
        response.get_data(as_text=True),
    )
    assert cancel
    assert b"<dd>0</dd>" in auth_client.get(cancel[1]).data
    assert saved_expenses() == before


def test_save_expense_updates_total_category_and_transaction_once(auth_client):
    before = saved_expenses()
    data = expense_data(auth_client)
    response = auth_client.post("/expenses/add", data=data)
    assert (response.status_code, response.location) == (303, "/profile")
    profile = auth_client.get(response.location).get_data(as_text=True)
    assert "Lunch" in profile
    assert re.search(r'<dt>Total spent</dt>\s*<dd[^>]*>₹125\.50</dd>', profile)
    assert re.search(r'<dt>Transactions</dt>\s*<dd[^>]*>1</dd>', profile)
    assert re.search(r'>Food</span>\s*<span[^>]*>₹125\.50 \(100%\)</span>', profile)
    with auth_client.session_transaction() as session:
        owner_id = session["user_id"]
    assert saved_expenses() == before + [{
        "user_id": owner_id, "amount": 125.50, "category": "Food",
        "date": data["date"], "description": "Lunch",
    }]
    assert b"<dd>1</dd>" in auth_client.get(response.location).data
    assert len(saved_expenses()) == len(before) + 1


def test_second_expense_with_blank_description_appears_in_date_filter(auth_client):
    data = expense_data(auth_client)
    assert auth_client.post("/expenses/add", data=data).status_code == 303
    other_date = (date.fromisoformat(data["date"]) - timedelta(days=1)).isoformat()
    response = auth_client.post("/expenses/add", data={
        **data, "date": other_date, "description": "  ", "amount": "0.01",
    })
    assert (response.status_code, response.location) == (303, "/profile")
    assert saved_expenses()[-1]["description"] is None
    filtered = auth_client.get("/profile", query_string={
        "start_date": other_date, "end_date": other_date,
    }).get_data(as_text=True)
    assert re.search(r'<dt>Transactions</dt>\s*<dd[^>]*>1</dd>', filtered)
    assert re.search(r'<td>—</td>[^<]*(?:<td>.*?</td>)[^<]*<td[^>]*>₹0\.01</td>', filtered)
    assert "Lunch" not in filtered


def test_posted_user_id_cannot_assign_expense_to_another_account(auth_client):
    other_client = auth_client.application.test_client()
    other_id = register_and_sign_in(other_client, "other@example.com")
    before = saved_expenses()
    description = "Mina's lunch; tea included"
    response = auth_client.post("/expenses/add", data={
        **expense_data(auth_client), "user_id": other_id, "description": description,
    })
    assert (response.status_code, response.location) == (303, "/profile")
    rows = saved_expenses()
    assert len(rows) == len(before) + 1
    with auth_client.session_transaction() as session:
        assert rows[-1]["user_id"] == session["user_id"]
    assert rows[-1]["description"] == description
    owner_profile = auth_client.get("/profile").get_data(as_text=True)
    assert description in unescape(owner_profile)
    other_profile = other_client.get("/profile").get_data(as_text=True)
    assert "tea included" not in other_profile
    assert "<dd>0</dd>" in other_profile


@pytest.mark.parametrize(("field", "value"), [
    ("amount", ""), ("amount", "0"), ("amount", "-1"), ("amount", "1.001"),
    ("amount", "NaN"), ("amount", "1e2"), ("amount", "9007199254740992.01"),
    ("amount", "1000000000.00"), ("amount", format(1e308, ".0f")),
    ("category", None), ("category", ""), ("category", "Unknown"),
    ("date", ""), ("date", "2026-2-01"), ("date", "2026-02-30"),
])
def test_invalid_expenses_retain_values_and_create_no_row(auth_client, field, value):
    before = saved_expenses()
    data = expense_data(auth_client)
    submission = {**data, field: value}
    if value is None:
        del submission[field]
    response = auth_client.post("/expenses/add", data=submission)
    assert response.status_code == 400
    form = expense_form(response)
    assert re.search(rf'id="{field}-error"[^>]*>\s*\S', form)
    if field != "amount":
        assert re.search(r'<input\b[^>]*name="amount"[^>]*value="125\.50"', form)
    if field != "category":
        assert re.search(r'<option\b[^>]*value="Food"[^>]*\sselected\b', form)
    if field != "date":
        assert re.search(rf'<input\b[^>]*name="date"[^>]*value="{data["date"]}"', form)
    assert "> Lunch </textarea>" in form
    assert saved_expenses() == before


def test_expense_accepts_maximum_amount_and_description_length(auth_client):
    data = expense_data(auth_client)
    description = "a" * 500
    response = auth_client.post("/expenses/add", data={
        **data, "amount": "999999999.99", "description": description,
    })
    assert response.status_code == 303
    assert saved_expenses()[-1]["description"] == description
    assert "₹999,999,999.99" in auth_client.get("/profile").get_data(as_text=True)


def test_expense_rejects_overlong_description(auth_client):
    before = saved_expenses()
    description = "a" * 501
    response = auth_client.post("/expenses/add", data={
        **expense_data(auth_client), "description": description,
    })
    assert response.status_code == 400
    form = expense_form(response)
    assert 'maxlength="500"' in form
    assert 'aria-describedby="description-error"' in form
    assert "Use 500 characters or fewer." in form
    assert f">{description}</textarea>" in form
    assert saved_expenses() == before


@pytest.mark.parametrize("method", ["GET", "POST"])
@pytest.mark.parametrize("stale", [False, True])
def test_expense_requires_an_existing_signed_in_user(client, method, stale):
    before = saved_expenses()
    if stale:
        with client.session_transaction() as session:
            session["user_id"] = 999
    response = client.open("/expenses/add", method=method)
    assert (response.status_code, response.location) == (302 if method == "GET" else 303, "/login")
    with client.session_transaction() as session:
        assert "user_id" not in session
    assert saved_expenses() == before


@pytest.mark.parametrize("invalid_token", [None, "invalid"])
def test_expense_requires_csrf_token(auth_client, invalid_token):
    before = saved_expenses()
    data = expense_data(auth_client)
    del data["csrf_token"]
    if invalid_token is not None:
        data["csrf_token"] = invalid_token
    assert auth_client.post("/expenses/add", data=data).status_code == 400
    assert saved_expenses() == before
