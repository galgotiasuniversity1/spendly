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


def test_signed_in_profile_renders_consistent_sample_data_and_allows_sign_out(client):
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
    assert re.search(r'href="/profile" aria-current="page">\s*Asha Mehta', html)
    assert html.count("<tr>") == 5
    for value in (
        "Sample data", "asha@example.com", "12 Jan 2026", "₹2,400",
        "<dd>4</dd>", "<dd>Food</dd>", "₹1,350", "₹600", "₹450",
        "Groceries", "Metro top-up", "Stationery", "Coffee",
        "cat-badge--food", "cat-badge--transport", "cat-badge--shopping",
    ):
        assert value in html

    context, = contexts
    totals = Counter()
    for transaction in context["transactions"]:
        totals[transaction["category"]] += transaction["amount"]
    assert totals == {item["category"]: item["amount"] for item in context["category_totals"]}
    assert context["summary"] == {
        "total_spent": sum(totals.values()),
        "transaction_count": len(context["transactions"]),
        "top_category": totals.most_common(1)[0][0],
    }

    logout = client.post("/logout", data={"csrf_token": form_token(response)})
    assert (logout.status_code, logout.location) == (303, "/")
    assert client.get("/profile").location == "/login"
