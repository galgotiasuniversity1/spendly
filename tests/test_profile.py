import re
import runpy
from collections import Counter
from pathlib import Path

import pytest
from flask import template_rendered

from database import db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "profile-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "profile.db")
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]
    app.config["TESTING"] = True
    return app.test_client()


def form_token(response):
    return re.search(rb'name="csrf_token" value="([^"]+)"', response.data)[1].decode()


def test_guest_cannot_open_profile(client):
    response = client.get("/profile")
    assert (response.status_code, response.location) == (302, "/login")
    assert b'href="/profile"' not in client.get("/").data


def test_signed_in_profile_renders_seed_data_and_allows_sign_out(client):
    login = client.get("/login")
    response = client.post("/login", data={
        "email": "demo@spendly.com",
        "password": "demo123",
        "csrf_token": form_token(login),
    })
    assert (response.status_code, response.location) == (303, "/profile")
    landing = client.get("/")
    assert b'href="/profile"' in landing.data
    assert b'aria-current="page"' not in landing.data

    contexts = []

    def capture_profile(sender, template, context, **kwargs):
        assert template.name == "profile.html"
        contexts.append(context)

    with template_rendered.connected_to(capture_profile, client.application):
        response = client.get("/profile")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert re.search(r'href="/profile" aria-current="page">\s*Demo User', html)
    assert html.count("<tr>") == 9
    for value in (
        "demo@spendly.com", "₹191.10", "<dd>8</dd>", "<dd>Bills</dd>",
        "Groceries", "Train fare", "Internet", "Lunch",
        "cat-badge--food", "cat-badge--transport", "cat-badge--shopping",
    ):
        assert value in html

    context, = contexts
    totals = Counter()
    for transaction in context["transactions"]:
        totals[transaction["category"]] += transaction["amount"]
    assert totals == {item["category"]: item["amount"] for item in context["category_totals"]}
    assert round(context["summary"]["total_spent"], 2) == 191.10
    assert context["summary"]["transaction_count"] == 8
    assert context["summary"]["top_category"] == "Bills"
    assert len(context["category_totals"]) == 7
    assert sum(item["pct"] for item in context["category_totals"]) == 100
    assert html.index("Groceries") < html.index("Lunch")

    logout = client.post("/logout", data={"csrf_token": form_token(response)})
    assert (logout.status_code, logout.location) == (303, "/")
    assert client.get("/profile").location == "/login"


def test_new_account_profile_is_empty_and_excludes_seed_data(client):
    client.post("/register", data={
        "name": "New User", "email": "new@example.com", "password": "password123",
    })
    login = client.get("/login")
    client.post("/login", data={
        "email": "new@example.com", "password": "password123",
        "csrf_token": form_token(login),
    })
    response = client.get("/profile")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    for value in ("New User", "₹0.00", "<dd>0</dd>", "No transactions yet.", "No category totals yet."):
        assert value in html
    assert "demo@spendly.com" not in html
    assert "Groceries" not in html


def test_missing_profile_user_clears_session(client):
    with client.session_transaction() as session:
        session["user_id"] = 999
    response = client.get("/profile")
    assert (response.status_code, response.location) == (302, "/login")
    assert client.get("/login").status_code == 200
