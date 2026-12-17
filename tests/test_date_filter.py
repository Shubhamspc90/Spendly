import datetime
import sqlite3

import pytest

from app import _build_date_presets, _subtract_months, app
import database.db as db_module
from database.db import init_db, insert_user, seed_db
from database.queries import get_recent_transactions


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "_DB_PATH", str(tmp_path / "date-filter.db"))
    init_db()
    user_id = insert_user("Date Tester", "date@example.com", "hashed-password")

    conn = db_module.get_db()
    conn.executemany(
        """
        INSERT INTO expenses (user_id, amount, category, date, description)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            (user_id, 10, "Food", "2026-12-14", "Before range"),
            (user_id, 20, "Bills", "2026-12-15", "On boundary"),
            (user_id, 30, "Food", "2026-12-16", "After range"),
        ],
    )
    conn.commit()
    conn.close()

    with app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user_id"] = user_id
        yield test_client


def test_custom_date_range_filters_summary_transactions_and_categories(client):
    response = client.get(
        "/profile?date_from=2026-12-15&date_to=2026-12-15"
    )
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'value="2026-12-15"' in page
    assert "₹20.00" in page
    assert "On boundary" in page
    assert "Bills" in page
    assert "100%" in page
    assert "Before range" not in page
    assert "After range" not in page
    assert "₹60.00" not in page
    assert "₹10.00" not in page
    assert "₹30.00" not in page


def test_missing_or_malformed_bound_falls_back_to_all_time(client):
    partial_response = client.get("/profile?date_from=2026-12-15")
    malformed_response = client.get(
        "/profile?date_from=not-a-date&date_to=2026-12-16"
    )

    for response in (partial_response, malformed_response):
        page = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "Before range" in page
        assert "On boundary" in page
        assert "After range" in page
        assert "₹60.00" in page
        assert 'aria-current="page"' in page


def test_reversed_date_range_flashes_error_and_falls_back_to_all_time(client):
    response = client.get(
        "/profile?date_from=2026-12-16&date_to=2026-12-14"
    )
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Start date must be before end date." in page
    assert page.count("Start date must be before end date.") == 1
    assert "Before range" in page
    assert "On boundary" in page
    assert "After range" in page
    assert "₹60.00" in page


def test_no_matching_date_range_shows_zero_summary_and_empty_breakdown(client):
    response = client.get(
        "/profile?date_from=2027-01-01&date_to=2027-01-31"
    )
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "₹0.00" in page
    assert "No transactions found for this date range." in page
    assert "Category Breakdown" not in page
    assert "Before range" not in page


def test_date_presets_render_and_all_time_has_no_query_parameters(client):
    response = client.get("/profile")
    page = response.get_data(as_text=True)
    today = datetime.date.today()
    this_month_start = today.replace(day=1).isoformat()

    assert 'href="/profile"' in page
    assert "This Month" in page
    assert "Last 3 Months" in page
    assert "Last 6 Months" in page
    assert (
        f'href="/profile?date_from={this_month_start}&amp;date_to={today.isoformat()}"'
        in page
    )
    assert (
        f'href="/profile?date_from={_subtract_months(today, 3).isoformat()}'
        f'&amp;date_to={today.isoformat()}"'
        in page
    )
    assert (
        f'href="/profile?date_from={_subtract_months(today, 6).isoformat()}'
        f'&amp;date_to={today.isoformat()}"'
        in page
    )


def test_date_presets_mark_the_matching_preset_active():
    today = datetime.date.today()
    date_from = today.replace(day=1).isoformat()
    date_to = today.isoformat()

    presets = _build_date_presets(date_from, date_to)

    assert [preset["label"] for preset in presets if preset["active"]] == ["This Month"]


def test_subtract_months_clamps_to_last_day_of_shorter_month():
    assert _subtract_months(datetime.date(2024, 3, 31), 1) == datetime.date(2024, 2, 29)


def test_database_initialization_preserves_existing_expenses(client):
    init_db()
    seed_db()

    conn = db_module.get_db()
    try:
        assert conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 3
        assert conn.execute(
            "SELECT COUNT(*) FROM users WHERE email = ?",
            ("date@example.com",),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM users WHERE email = ?",
            ("demo@spendly.com",),
        ).fetchone()[0] == 0
    finally:
        conn.close()


def test_profile_displays_unknown_member_date_instead_of_current_month(client):
    with client.session_transaction() as session:
        user_id = session["user_id"]

    conn = db_module.get_db()
    conn.execute("UPDATE users SET created_at = NULL WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

    response = client.get("/profile")

    assert response.status_code == 200
    assert "Member since Unknown" in response.get_data(as_text=True)


def test_recent_transactions_respect_limit_and_sort_newest_first(client):
    with client.session_transaction() as session:
        user_id = session["user_id"]

    conn = db_module.get_db()
    conn.executemany(
        """
        INSERT INTO expenses (user_id, amount, category, date, description)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            (user_id, index, "Food", f"2026-12-{index:02}", f"Transaction {index}")
            for index in range(1, 13)
        ],
    )
    conn.commit()
    conn.close()

    transactions = get_recent_transactions(
        user_id, limit=10, date_from="2026-12-01", date_to="2026-12-12"
    )

    assert len(transactions) == 10
    assert transactions[0]["description"] == "Transaction 12"
    assert transactions[-1]["description"] == "Transaction 3"


def test_database_enforces_expense_user_foreign_key(client):
    conn = db_module.get_db()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
            conn.execute(
                """
                INSERT INTO expenses (user_id, amount, category, date, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (999999, 1, "Food", "2026-12-16", "Orphan expense"),
            )
    finally:
        conn.close()
