import sqlite3
from calendar import monthrange
from contextlib import closing
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash


DB_PATH = Path(__file__).resolve().parents[1] / "expense_tracker.db"


def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    with closing(get_db()) as connection, connection:
        connection.execute("BEGIN")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                description TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)


def seed_db():
    with closing(get_db()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return

        user = connection.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        )
        today = date.today()
        last_day = monthrange(today.year, today.month)[1]
        samples = (
            (1, 12.50, "Food", "Lunch"),
            (5, 8.75, "Transport", "Train fare"),
            (9, 65.00, "Bills", "Internet"),
            (13, 22.50, "Health", "Pharmacy"),
            (17, 15.00, "Entertainment", "Cinema"),
            (21, 34.95, "Shopping", "Clothing"),
            (25, 5.00, "Other", "Postage"),
            (last_day, 27.40, "Food", "Groceries"),
        )
        connection.executemany(
            """
            INSERT INTO expenses (user_id, amount, category, date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (user.lastrowid, amount, category, today.replace(day=day).isoformat(), description)
                for day, amount, category, description in samples
            ],
        )
