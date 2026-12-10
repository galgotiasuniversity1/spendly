from contextlib import closing

import pytest

from database import db, queries


@pytest.fixture
def accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "queries.db")
    db.init_db()
    with closing(db.get_db()) as connection, connection:
        connection.executemany(
            "INSERT INTO users (id, name, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "First User", "first@example.com", "unused", "2026-01-12"),
                (2, "Second User", "second@example.com", "unused", None),
            ],
        )
    return 1, 2


def add_expenses(rows):
    with closing(db.get_db()) as connection, connection:
        connection.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            rows,
        )


def test_identity_and_empty_queries(accounts):
    first, second = accounts
    assert queries.get_user_by_id(first) == {
        "name": "First User",
        "email": "first@example.com",
        "member_since": "January 2026",
    }
    assert queries.get_user_by_id(second)["member_since"] == "—"
    assert queries.get_user_by_id(99) is None
    assert queries.get_summary_stats(first) == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }
    assert queries.get_recent_transactions(first) == []
    assert queries.get_category_breakdown(first) == []


def test_latest_transactions_are_limited_but_totals_cover_all_expenses(accounts):
    first, second = accounts
    add_expenses(
        [(first, 1, "Food", "2026-01-01", str(index)) for index in range(11)]
        + [
            (first, 11, "Bills", "2026-01-02", "Newest"),
            (second, 100, "Shopping", "2026-01-03", "Private"),
        ]
    )
    history = queries.get_recent_transactions(first)
    assert len(history) == 10
    assert isinstance(history[0]["id"], int)
    assert {key: value for key, value in history[0].items() if key != "id"} == {
        "date": "2026-01-02",
        "description": "Newest",
        "category": "Bills",
        "amount": 11,
    }
    assert [item["description"] for item in history[1:]] == [
        str(i) for i in range(10, 1, -1)
    ]
    assert queries.get_recent_transactions(first, limit=2) == history[:2]
    assert queries.get_summary_stats(first) == {
        "total_spent": 22,
        "transaction_count": 12,
        "top_category": "Bills",
    }
    assert queries.get_category_breakdown(first) == [
        {"name": "Bills", "amount": 11, "pct": 50},
        {"name": "Food", "amount": 11, "pct": 50},
    ]


@pytest.mark.parametrize("amount", [1, 0])
def test_category_shares_adjust_first_category_for_rounding(accounts, amount):
    first, _ = accounts
    add_expenses(
        [(first, amount, name, "2026-01-01", None) for name in ("Z", "A", "B")]
    )
    assert queries.get_category_breakdown(first) == [
        {"name": "A", "amount": amount, "pct": 34},
        {"name": "B", "amount": amount, "pct": 33},
        {"name": "Z", "amount": amount, "pct": 33},
    ]
