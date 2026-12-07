import runpy
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest
from werkzeug.security import check_password_hash

from database import db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "registration-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "registration.db")
    return runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]


def registered_users():
    with closing(db.get_db()) as connection:
        return connection.execute("SELECT * FROM users WHERE id > 1").fetchall()


def test_register_displays_form(app):
    response = app.test_client().get("/register")
    assert response.status_code == 200
    assert app.test_client().head("/register").status_code == 200
    for attribute in ('name="name"', 'name="email"', 'name="password"',
                      'action="/register"', 'minlength="8"'):
        assert attribute in response.get_data(as_text=True)


def test_register_creates_user_and_redirects_to_login(app):
    password = " my password "
    response = app.test_client().post("/register", data={
        "name": " Aditi Kulkarni ", "email": " ADITI@example.com ", "password": password,
    })
    assert response.status_code == 303
    assert response.headers["Location"] == "/login"
    user, = registered_users()
    assert user["name"] == "Aditi Kulkarni"
    assert user["email"] == "aditi@example.com"
    assert user["created_at"]
    assert check_password_hash(user["password_hash"], password)


@pytest.mark.parametrize(("fields", "message"), [
    ({"password": ""}, "Enter your name, email address, and password."),
    ({"name": "  "}, "Enter your name, email address, and password."),
    ({"email": "invalid"}, "Enter a valid email address."),
    ({"password": "short77"}, "Use at least 8 characters"),
])
def test_register_rejects_invalid_input(app, fields, message):
    data = {"name": "Aditi", "email": "aditi@example.com", "password": "private-password"}
    data.update(fields)
    response = app.test_client().post("/register", data=data)
    body = response.get_data(as_text=True)
    assert response.status_code == 400
    assert message in body
    assert f'value="{data["name"].strip()}"' in body
    assert f'value="{data["email"]}"' in body
    if data["password"]:
        assert data["password"] not in body
    assert registered_users() == []


@pytest.mark.parametrize("email", ["demo@spendly.com", "ADITI@example.com"])
def test_register_rejects_existing_email(app, email):
    with closing(db.get_db()) as connection, connection:
        connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Existing", "Aditi@Example.com", "unused"),
        )
    response = app.test_client().post("/register", data={
        "name": "New User", "email": email, "password": "long-enough",
    })
    assert response.status_code == 409
    assert b"already uses this email address" in response.data
    assert len(registered_users()) == 1


def test_register_concurrent_duplicates_create_one_user(app):
    def submit(email):
        return app.test_client().post("/register", data={
            "name": "Aditi", "email": email, "password": "long-enough",
        }).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = sorted(executor.map(submit, ["aditi@example.com", "ADITI@example.com"]))

    assert statuses == [303, 409]
    assert len(registered_users()) == 1
