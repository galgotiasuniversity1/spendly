import re
import runpy
from contextlib import closing
from pathlib import Path

import pytest

from database import db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "date-filter-test-key")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "filter.db")
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / "app.py"))["app"]
    app.config["TESTING"] = True
    with closing(db.get_db()) as connection, connection:
        connection.execute("DELETE FROM expenses")
        connection.execute(
            "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'Other', 'other@example.com', 'unused')"
        )
        connection.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
            [(1, 1, "Food", "2026-01-02", f"Food row {i:02}") for i in range(11)]
            + [
                (1, 9, "Bills", "2026-01-03", "Upper boundary"),
                (1, 50, "Travel", "2026-01-01", "Before range"),
                (1, 100, "Travel", "2026-01-04", "After range"),
                (2, 500, "Private", "2026-01-02", "Other account"),
            ],
        )
    return app.test_client()


@pytest.fixture
def auth_client(client):
    login = client.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', login)
    assert token, "The login form must provide a CSRF token"
    response = client.post("/login", data={
        "email": "demo@spendly.com",
        "password": "demo123",
        "csrf_token": token[1],
    })
    assert (response.status_code, response.location) == (303, "/profile")
    return client


@pytest.mark.parametrize("query", [{}, {"start_date": "2026-01-02"}, {"end_date": "invalid"}])
def test_guest_redirects_before_validation(client, query):
    response = client.get("/profile", query_string=query)
    assert (response.status_code, response.location) == (302, "/login")


def test_filter_applies_before_limit_and_totals_include_all_matches(auth_client):
    response = auth_client.get("/profile?start_date=2026-01-02&end_date=2026-01-03")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "<dd>12</dd>" in html
    assert "<dd>Food</dd>" in html
    assert all(value in html for value in ("20.00</dd>", "11.00 (55%)", "9.00 (45%)"))
    rows = ["Upper boundary"] + [f"Food row {i:02}" for i in range(10, 1, -1)]
    positions = [html.index(row) for row in rows]
    assert positions == sorted(positions)
    assert html.count("<tr>") == 11
    assert all(value not in html for value in ("Before range", "After range", "Other account"))


def test_filter_form_keeps_dates_on_reload_and_clear_restores_all_time(auth_client):
    filtered_url = "/profile?start_date=2026-01-02&end_date=2026-01-03"
    for response in (auth_client.get(filtered_url), auth_client.get(filtered_url)):
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        form = re.search(r'<form\b(?=[^>]*\bmethod="get")(?=[^>]*\baction="/profile")[^>]*>(.*?)</form>', html, re.S)
        assert form, "The date controls must submit GET /profile"
        assert '<label for="start_date">Start date</label>' in form[1]
        assert '<label for="end_date">End date</label>' in form[1]
        assert re.search(r'<button\b[^>]*>\s*Apply\s*</button>', form[1])
        assert re.search(r'name="start_date"\s+value="2026-01-02"', form[1])
        assert re.search(r'name="end_date"\s+value="2026-01-03"', form[1])

    clear_link = re.search(r'<a\b[^>]*href="([^"]+)"[^>]*>\s*Clear\s*</a>', form[1])
    assert clear_link and clear_link[1] == "/profile"
    response = auth_client.get(clear_link[1])
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "<dd>14</dd>" in html
    assert re.search(r'name="start_date"\s+value=""', html)
    assert re.search(r'name="end_date"\s+value=""', html)


@pytest.mark.parametrize(("start", "end", "count"), [
    ("", "", 14), ("2026-01-03", "", 2), ("", "2026-01-02", 12),
    ("2026-01-03", "2026-01-03", 1), ("2027-01-01", "", 0),
])
def test_range_variants(auth_client, start, end, count):
    response = auth_client.get("/profile", query_string={"start_date": start, "end_date": end})
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert f"<dd>{count}</dd>" in html
    if count == 0:
        assert "₹0.00</dd>" in html
        assert "<dd>—</dd>" in html
        assert "No transactions in this date range." in html
        assert "No category totals in this date range." in html


@pytest.mark.parametrize(("start", "end", "shown_start", "shown_end", "message"), [
    ("20260102", "2026-01-03", "", "2026-01-03", "Enter a valid start date"),
    ("2026-02-30", "2026-01-03", "", "2026-01-03", "Enter a valid start date"),
    ("2026-01-02", "2026-02-29", "2026-01-02", "", "Enter a valid end date"),
    ("2026-01-04", "2026-01-03", "2026-01-04", "2026-01-03", "End date must be on or after start date."),
])
def test_invalid_range_retains_valid_values_and_hides_results(auth_client, start, end, shown_start, shown_end, message):
    response = auth_client.get("/profile", query_string={"start_date": start, "end_date": end})
    assert response.status_code == 400
    html = response.get_data(as_text=True)
    assert message in html
    assert re.search(rf'name="start_date"\s+value="{shown_start}"', html)
    assert re.search(rf'name="end_date"\s+value="{shown_end}"', html)
    assert "Spending summary" not in html
    assert "Recent transactions" not in html
    assert "Category breakdown" not in html


def test_filter_requests_leave_expenses_unchanged(auth_client):
    with closing(db.get_db()) as connection:
        before = connection.execute("SELECT * FROM expenses ORDER BY id").fetchall()

    assert auth_client.get("/profile?start_date=2026-01-02").status_code == 200
    assert auth_client.get("/profile?end_date=2026-02-30").status_code == 400

    with closing(db.get_db()) as connection:
        after = connection.execute("SELECT * FROM expenses ORDER BY id").fetchall()
    assert after == before
