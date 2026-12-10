import re
import runpy
from pathlib import Path

import pytest

from database import db, queries


def csrf_token(response):
    return re.search(r'name="csrf_token" value="([^"]+)"', response.text)[1]


@pytest.fixture
def expenses(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "delete-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "expenses.db")
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]
    app.config["TESTING"] = True

    def account(name):
        client = app.test_client()
        email = f"{name}@example.com"
        assert (
            client.post(
                "/register",
                data={
                    "name": name,
                    "email": email,
                    "password": "password123",
                },
            ).status_code
            == 303
        )
        assert (
            client.post(
                "/login",
                data={
                    "email": email,
                    "password": "password123",
                    "csrf_token": csrf_token(client.get("/login")),
                },
            ).status_code
            == 303
        )
        with client.session_transaction() as session:
            return client, session["user_id"]

    owner, owner_id = account("Owner")
    _, other_id = account("Other")
    queries.insert_expense(owner_id, 10, "Transport", "2026-01-01", None)
    queries.insert_expense(owner_id, 25.5, "Food", "2026-01-02", "Lunch")
    queries.insert_expense(other_id, 40, "Health", "2026-01-02", "Pharmacy")
    target, survivor = queries.get_recent_transactions(owner_id)
    foreign = queries.get_recent_transactions(other_id)[0]
    return app, owner, owner_id, other_id, target["id"], survivor["id"], foreign["id"]


def test_confirmation_cancel_and_delete_refresh_profile(expenses):
    _, client, owner_id, other_id, target, survivor, foreign = expenses
    path = f"/expenses/{target}/delete"
    assert f'href="{path}"' in client.get("/profile").text
    confirmation = client.get(path)
    assert confirmation.status_code == 200
    for detail in ("₹25.50", "Food", "2026-01-02", "Lunch"):
        assert detail in confirmation.text
    assert '<a href="/profile">Cancel</a>' in confirmation.text
    assert "Lunch" in client.get("/profile").text
    assert queries.get_expense(target, owner_id) is not None
    assert "<dt>Description</dt>" not in client.get(f"/expenses/{survivor}/delete").text

    data = {"csrf_token": csrf_token(confirmation)}
    response = client.post(path, data=data)
    assert (response.status_code, response.location) == (303, "/profile")
    profile = client.get(response.location).text
    assert "Lunch" not in profile
    assert '<dd class="profile-money">₹10.00</dd>' in profile
    assert "<dd>1</dd>" in profile
    assert "₹10.00 (100%)" in profile
    filtered = client.get("/profile?start_date=2026-01-02&end_date=2026-01-02").text
    assert "No transactions in this date range." in filtered
    assert "No category totals in this date range." in filtered
    assert client.post(path, data=data).status_code == 404
    assert queries.get_expense(target, owner_id) is None
    assert queries.get_expense(survivor, owner_id) is not None
    assert queries.get_expense(foreign, other_id) is not None


def test_delete_requires_authentication_and_valid_csrf(expenses):
    app, owner, owner_id, _, target, _, _ = expenses
    path = f"/expenses/{target}/delete"
    guest = app.test_client()
    for method, status in (("GET", 302), ("POST", 303)):
        response = guest.open(path, method=method)
        assert (response.status_code, response.location) == (status, "/login")
        with guest.session_transaction() as session:
            session["user_id"] = 99999
        response = guest.open(path, method=method)
        assert (response.status_code, response.location) == (status, "/login")
        with guest.session_transaction() as session:
            assert not session

    assert owner.get(path).status_code == 200
    for data in ({}, {"csrf_token": "invalid"}):
        assert owner.post(path, data=data).status_code == 400
    assert queries.get_expense(target, owner_id) is not None


def test_delete_hides_missing_and_foreign_expenses(expenses):
    _, owner, _, other_id, target, _, foreign = expenses
    data = {"csrf_token": csrf_token(owner.get(f"/expenses/{target}/delete"))}
    for expense_id in (99999, foreign):
        path = f"/expenses/{expense_id}/delete"
        assert owner.get(path).status_code == 404
        assert owner.post(path, data=data).status_code == 404
    assert queries.get_expense(foreign, other_id) is not None
