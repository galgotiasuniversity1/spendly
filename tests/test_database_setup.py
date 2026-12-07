import runpy
import sqlite3
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest
from werkzeug.security import check_password_hash

from database import db


@pytest.fixture
def database_path(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", path)
    return path


def test_schema_and_constraints(database_path):
    db.init_db()
    db.init_db()
    with closing(db.get_db()) as connection:
        user = ("Name", "name@example.com", "hash")
        connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)", user
        )
        assert connection.execute("SELECT created_at FROM users").fetchone()["created_at"]
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)", user
            )
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            connection.execute(
                "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
                (999, 12.50, "Food", "2026-01-01"),
            )


def test_concurrent_and_repeated_seeding(database_path):
    db.init_db()
    with ThreadPoolExecutor(max_workers=2) as executor:
        tasks = [executor.submit(db.seed_db) for _ in range(2)]
        for task in tasks:
            task.result()
    db.seed_db()
    with closing(db.get_db()) as connection:
        user, = connection.execute("SELECT * FROM users").fetchall()
        expenses = connection.execute("SELECT * FROM expenses ORDER BY id").fetchall()
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    assert check_password_hash(user["password_hash"], "demo123")
    assert len(expenses) == 8
    assert {expense["user_id"] for expense in expenses} == {user["id"]}
    assert [expense["category"] for expense in expenses] == [
        "Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other", "Food"
    ]
    today = date.today()
    last_day = monthrange(today.year, today.month)[1]
    assert [expense["date"] for expense in expenses] == [
        today.replace(day=day).isoformat() for day in (1, 5, 9, 13, 17, 21, 25, last_day)
    ]


def test_seed_skips_database_with_existing_user(database_path):
    db.init_db()
    with closing(db.get_db()) as connection, connection:
        connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Existing User", "existing@example.com", "hash"),
        )
    db.seed_db()
    with closing(db.get_db()) as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0


def test_seed_rolls_back_after_expense_failure(database_path):
    db.init_db()
    with closing(db.get_db()) as connection, connection:
        connection.execute("""
            CREATE TRIGGER reject_transport BEFORE INSERT ON expenses
            WHEN NEW.category = 'Transport'
            BEGIN
                SELECT RAISE(ABORT, 'sample expense rejected');
            END
        """)
    with pytest.raises(sqlite3.IntegrityError, match="sample expense rejected"):
        db.seed_db()
    with closing(db.get_db()) as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0


def test_app_initializes_database_on_import(database_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "database-test-key")
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = runpy.run_path(str(app_path))["app"]
    assert database_path.is_file()
    assert app.test_client().get("/").status_code == 200
    with closing(db.get_db()) as connection:
        assert connection.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 8
