from contextlib import closing
from datetime import datetime

from database.db import get_db


def insert_expense(user_id, amount, category, expense_date, description):
    with closing(get_db()) as connection, connection:
        connection.execute(
            """
            INSERT INTO expenses (user_id, amount, category, date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, amount, category, expense_date, description),
        )


def get_expense(expense_id, user_id):
    with closing(get_db()) as connection:
        row = connection.execute(
            """
            SELECT amount, category, date, description
            FROM expenses WHERE id = ? AND user_id = ?
            """,
            (expense_id, user_id),
        ).fetchone()
    return dict(row) if row is not None else None


def update_expense(expense_id, user_id, amount, category, expense_date, description):
    with closing(get_db()) as connection, connection:
        cursor = connection.execute(
            """
            UPDATE expenses SET amount = ?, category = ?, date = ?, description = ?
            WHERE id = ? AND user_id = ?
            """,
            (amount, category, expense_date, description, expense_id, user_id),
        )
        return cursor.rowcount == 1


def delete_expense(expense_id, user_id):
    with closing(get_db()) as connection, connection:
        cursor = connection.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        )
        return cursor.rowcount == 1


def get_user_by_id(user_id):
    with closing(get_db()) as connection:
        user = connection.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    if user is None:
        return None
    created_at = user["created_at"]
    return {
        "name": user["name"],
        "email": user["email"],
        "member_since": (
            datetime.fromisoformat(created_at).strftime("%B %Y") if created_at else "—"
        ),
    }


def _expense_filter(user_id, start_date, end_date):
    predicate = "user_id = ?"
    params = [user_id]
    if start_date is not None:
        predicate += " AND date >= ?"
        params.append(start_date)
    if end_date is not None:
        predicate += " AND date <= ?"
        params.append(end_date)
    return predicate, params


def get_recent_transactions(user_id, limit=10, *, start_date=None, end_date=None):
    predicate, params = _expense_filter(user_id, start_date, end_date)
    with closing(get_db()) as connection:
        rows = connection.execute(
            f"""
            SELECT id, date, description, category, amount
            FROM expenses WHERE {predicate}
            ORDER BY date DESC, id DESC LIMIT ?
            """,
            (*params, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def get_summary_stats(user_id, *, start_date=None, end_date=None):
    predicate, params = _expense_filter(user_id, start_date, end_date)
    with closing(get_db()) as connection:
        summary = connection.execute(
            f"""
            WITH filtered AS (
                SELECT amount, category FROM expenses WHERE {predicate}
            )
            SELECT COALESCE(SUM(amount), 0) AS total_spent,
                   COUNT(*) AS transaction_count,
                   COALESCE((
                       SELECT category FROM filtered
                       GROUP BY category ORDER BY SUM(amount) DESC, category LIMIT 1
                   ), '—') AS top_category
            FROM filtered
            """,
            params,
        ).fetchone()
    return dict(summary)


def get_category_breakdown(user_id, *, start_date=None, end_date=None):
    predicate, params = _expense_filter(user_id, start_date, end_date)
    with closing(get_db()) as connection:
        rows = connection.execute(
            f"""
            SELECT category AS name, SUM(amount) AS amount
            FROM expenses WHERE {predicate}
            GROUP BY category ORDER BY amount DESC, name
            """,
            params,
        ).fetchall()
    if not rows:
        return []

    total = sum(row["amount"] for row in rows)
    breakdown = []
    for row in rows:
        share = row["amount"] / total if total else 1 / len(rows)
        breakdown.append({**dict(row), "pct": round(100 * share)})
    breakdown[0]["pct"] += 100 - sum(item["pct"] for item in breakdown)
    return breakdown
