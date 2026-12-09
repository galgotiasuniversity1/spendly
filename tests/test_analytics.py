import re
import runpy
from pathlib import Path

import pytest

from database import db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "analytics-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "analytics.db")
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]
    app.config["TESTING"] = True
    return app.test_client()


def test_guest_cannot_see_or_open_analytics(client):
    assert b'href="/analytics"' not in client.get("/").data
    response = client.get("/analytics")
    assert (response.status_code, response.location) == (302, "/login")


def test_signed_in_user_can_open_analytics_and_see_active_nav_link(client):
    login = client.get("/login")
    token = re.search(rb'name="csrf_token" value="([^"]+)"', login.data)[1].decode()
    response = client.post("/login", data={
        "email": "demo@spendly.com",
        "password": "demo123",
        "csrf_token": token,
    })
    assert response.location == "/profile"
    assert b'href="/analytics">Analytics</a>' in client.get("/profile").data

    response = client.get("/analytics")
    assert response.status_code == 200
    assert b"Coming soon" in response.data
    assert b"Advanced Analytics" in response.data
    assert b'href="/analytics" aria-current="page">Analytics</a>' in response.data
    assert b'href="/profile" aria-current="page"' not in response.data


def test_analytics_rejects_a_stale_session(client):
    with client.session_transaction() as session:
        session["user_id"] = -1
    assert client.get("/analytics").location == "/login"
    with client.session_transaction() as session:
        assert "user_id" not in session
