import re
import runpy
from pathlib import Path

import pytest

from database import db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "auth-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "auth.db")
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]
    app.config["TESTING"] = True
    return app.test_client()


def form_token(response):
    return re.search(rb'name="csrf_token" value="([^"]+)"', response.data)[1].decode()


def test_registered_user_can_sign_in_and_sign_out(client):
    password = " my password "
    response = client.post("/register", data={
        "name": "Aditi", "email": "aditi@example.com", "password": password,
    }, follow_redirects=True)
    assert response.request.path == "/login"
    response = client.post("/login", data={
        "email": " ADITI@example.com ", "password": password,
        "csrf_token": form_token(response),
    })
    assert (response.status_code, response.location) == (303, "/profile")
    assert client.get("/login").location == "/profile"
    assert b"Sign out" in client.get("/privacy").data
    landing = client.get("/")
    assert b'action="/logout"' in landing.data
    response = client.post("/logout", data={"csrf_token": form_token(landing)})
    assert (response.status_code, response.location) == (303, "/")
    assert b'href="/login"' in client.get("/").data
    with client.session_transaction() as session:
        assert not session


@pytest.mark.parametrize(("email", "password", "status", "message"), [
    ("demo@spendly.com", "", 400, b"Enter your email address and password."),
    ("unknown@example.com", "private-password", 401, b"Incorrect email address or password."),
    ("demo@spendly.com", "private-password", 401, b"Incorrect email address or password."),
])
def test_invalid_credentials_keep_guest_signed_out(client, email, password, status, message):
    response = client.post("/login", data={
        "email": email, "password": password, "csrf_token": form_token(client.get("/login")),
    })
    assert response.status_code == status
    assert message in response.data
    assert f'value="{email}"'.encode() in response.data
    assert b"private-password" not in response.data
    assert b"Sign out" not in client.get("/").data


def test_auth_forms_reject_missing_invalid_and_cross_session_tokens(client):
    credentials = {"email": "demo@spendly.com", "password": "demo123"}
    token = form_token(client.get("/login"))
    other = client.application.test_client()
    other_token = form_token(other.get("/login"))
    for fields in ({}, {"csrf_token": "invalid"}, {"csrf_token": other_token}):
        assert client.post("/login", data={**credentials, **fields}).status_code == 400
    assert b"Sign out" not in client.get("/").data
    response = client.post("/logout")
    assert (response.status_code, response.location) == (303, "/login")
    assert client.post("/login", data={**credentials, "csrf_token": token}).status_code == 303
    assert client.get("/logout").status_code == 405
    for fields in ({}, {"csrf_token": token}, {"csrf_token": other_token}):
        assert client.post("/logout", data=fields).status_code == 400
    assert b"Sign out" in client.get("/").data


def test_signed_in_user_cannot_open_or_submit_registration(client):
    token = form_token(client.get("/login"))
    assert client.post("/login", data={
        "email": "demo@spendly.com", "password": "demo123", "csrf_token": token,
    }).status_code == 303

    response = client.get("/register")
    assert (response.status_code, response.location) == (302, "/profile")
    response = client.post("/register", data={
        "name": "Aditi", "email": "aditi@example.com", "password": "long-enough",
    })
    assert (response.status_code, response.location) == (303, "/profile")
    with db.get_db() as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
