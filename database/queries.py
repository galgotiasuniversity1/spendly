from contextlib import closing
from datetime import datetime

from database.db import get_db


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
        "member_since": datetime.fromisoformat(created_at).strftime("%B %Y") if created_at else "—",
    }


def get_recent_transactions(user_id, limit=10):
    with closing(get_db()) as connection:
        rows = connection.execute(
            """
            SELECT date, description, category, amount
            FROM expenses WHERE user_id = ?
            ORDER BY date DESC, id DESC LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def get_summary_stats(user_id):
    with closing(get_db()) as connection:
        summary = connection.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS total_spent,
                   COUNT(*) AS transaction_count,
                   COALESCE((
                       SELECT category FROM expenses WHERE user_id = ?
                       GROUP BY category ORDER BY SUM(amount) DESC, category LIMIT 1
                   ), '—') AS top_category
            FROM expenses WHERE user_id = ?
            """,
            (user_id, user_id),
        ).fetchone()
    return dict(summary)


def get_category_breakdown(user_id):
    with closing(get_db()) as connection:
        rows = connection.execute(
            """
            SELECT category AS name, SUM(amount) AS amount
            FROM expenses WHERE user_id = ?
            GROUP BY category ORDER BY amount DESC, name
            """,
            (user_id,),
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
