import re
import runpy
from contextlib import closing
from pathlib import Path

import pytest

from database import db, queries


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "edit-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "expenses.db")
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]
    app.config["TESTING"] = True

    def account(email):
        client = app.test_client()
        assert (
            client.post(
                "/register",
                data={
                    "name": email,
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
                    "csrf_token": token(client.get("/login").text),
                },
            ).status_code
            == 303
        )
        with client.session_transaction() as session:
            user_id = session["user_id"]
        queries.insert_expense(user_id, 1234.5, "Food", "2026-01-02", "Lunch")
        return client, queries.get_recent_transactions(user_id)[0]["id"]

    owner, expense_id = account("owner@example.com")
    other, other_id = account("other@example.com")
    return app, owner, expense_id, other, other_id


def token(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html)[1]


def row(expense_id):
    with closing(db.get_db()) as connection:
        return dict(
            connection.execute(
                "SELECT * FROM expenses WHERE id = ?",
                (expense_id,),
            ).fetchone()
        )


def submission(client, path):
    return {
        "csrf_token": token(client.get(path).text),
        "amount": "25.75",
        "category": "Shopping",
        "date": "2026-01-03",
        "description": " Groceries ",
    }


def test_edit_prefills_and_updates_existing_expense(setup):
    _, client, expense_id, _, other_id = setup
    path = f"/expenses/{expense_id}/edit"
    before = row(expense_id)
    profile = client.get("/profile").text
    assert f'href="{path}"' in profile
    assert f'href="/expenses/{other_id}/edit"' not in profile
    form = client.get(path).text
    for value in (
        "Edit expense",
        'value="1234.50"',
        'value="Food" selected',
        'value="2026-01-02"',
        "Lunch</textarea>",
        'href="/profile">Cancel',
    ):
        assert value in form
    client.get("/profile")
    assert row(expense_id) == before

    data = submission(client, path)
    for _ in range(2):
        response = client.post(path, data=data)
        assert response.status_code == 303
        assert response.location == "/profile"
    assert row(expense_id) == {
        **before,
        "amount": 25.75,
        "category": "Shopping",
        "date": "2026-01-03",
        "description": "Groceries",
    }
    profile = client.get("/profile").text
    assert profile.count("₹25.75") >= 3
    assert "Shopping" in profile
    assert client.get("/profile").text.count('/edit"') == 1
    assert "Groceries" not in client.get("/profile?end_date=2026-01-02").text
    assert "Groceries" in client.get("/profile?start_date=2026-01-03").text
    assert client.post(path, data={**data, "description": "  "}).status_code == 303
    assert row(expense_id)["description"] is None
    assert "<td>—</td>" in client.get("/profile").text
    assert "></textarea>" in client.get(path).text


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("amount", "0"),
        ("amount", "1.001"),
        ("category", "Unknown"),
        ("date", "2026-02-30"),
        ("description", "a" * 501),
    ],
)
def test_invalid_edit_preserves_expense(setup, field, value):
    _, client, expense_id, _, _ = setup
    path = f"/expenses/{expense_id}/edit"
    before = row(expense_id)
    response = client.post(path, data={**submission(client, path), field: value})
    assert response.status_code == 400
    assert f'id="{field}-error"' in response.text
    assert 'value="25.75"' in response.text or field == "amount"
    assert row(expense_id) == before


def test_edit_checks_session_csrf_and_ownership(setup):
    app, client, expense_id, _, other_id = setup
    path = f"/expenses/{expense_id}/edit"
    before, other_before = row(expense_id), row(other_id)
    data = submission(client, path)
    for target in (other_id, other_id + 1000):
        forbidden_path = f"/expenses/{target}/edit"
        assert client.get(forbidden_path).status_code == 404
        assert client.post(forbidden_path, data=data).status_code == 404
    for csrf_token in ("", "invalid"):
        assert (
            client.post(path, data={**data, "csrf_token": csrf_token}).status_code
            == 400
        )
    guest = app.test_client()
    for method, status in (("GET", 302), ("POST", 303)):
        for stale in (False, True):
            if stale:
                with guest.session_transaction() as session:
                    session["user_id"] = other_id + 1000
            response = guest.open(path, method=method)
            assert response.status_code == status
            assert response.location == "/login"
            with guest.session_transaction() as session:
                assert "user_id" not in session
    assert row(expense_id) == before
    assert row(other_id) == other_before
