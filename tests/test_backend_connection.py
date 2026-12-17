import datetime
import pytest
import database.db as db_module
from database.db import init_db, seed_db
from database.queries import (
    get_user_by_id,
    get_summary_stats,
    get_recent_transactions,
    get_category_breakdown,
)

# Use a fixture to ensure a fresh database for each test module.
@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "_DB_PATH", str(tmp_path / "backend-connection.db"))
    init_db()
    seed_db()
    yield

# Demo user id is expected to be 1
DEMO_USER_ID = 1

# Helper to parse date string into datetime for comparison
def parse_date(date_str: str) -> datetime.date:
    return datetime.datetime.strptime(date_str, "%b %d, %Y").date()


def test_get_user_by_id_valid(db):
    user = get_user_by_id(DEMO_USER_ID)
    assert user is not None
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    # created_at should be a string
    assert isinstance(user["created_at"], str)


def test_get_user_by_id_invalid(db):
    assert get_user_by_id(9999) is None


def test_get_summary_stats_with_expenses(db):
    stats = get_summary_stats(DEMO_USER_ID)
    assert stats["total_spent"] == 346.24
    assert stats["transaction_count"] == 8
    assert stats["top_category"] == "Bills"


def test_get_summary_stats_no_expenses(db):
    # Insert a new user without expenses
    import sqlite3
    from database.db import get_db
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("No Spend", "nose@gmail.com", "dummyhash"),
    )
    new_user_id = cur.lastrowid
    conn.commit()
    cur.close()
    conn.close()
    stats = get_summary_stats(new_user_id)
    assert stats["total_spent"] == 0.0
    assert stats["transaction_count"] == 0
    assert stats["top_category"] == "—"


def test_get_recent_transactions_with_expenses(db):
    recent = get_recent_transactions(DEMO_USER_ID)
    assert len(recent) == 8
    # Most recent date should be the last seed entry: 2026-12-08
    assert parse_date(recent[0]["date"]) == datetime.date(2026, 12, 8)
    # Amounts rounded correctly
    assert recent[0]["amount"] == 20.0  # Food duplicate


def test_get_recent_transactions_no_expenses(db):
    # Use same user from previous test but we didn't store id; create new
    import sqlite3
    from database.db import get_db
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("No TX", "notx@gmail.com", "dummy"),
    )
    user_id = cur.lastrowid
    conn.commit()
    cur.close()
    conn.close()
    recent = get_recent_transactions(user_id)
    assert recent == []


def test_get_category_breakdown_with_expenses(db):
    breakdown = get_category_breakdown(DEMO_USER_ID)
    assert len(breakdown) == 7
    assert sum(b["pct"] for b in breakdown) == 100
    # Bills should have the highest amount
    assert breakdown[0]["category"] == "Bills"


def test_get_category_breakdown_no_expenses(db):
    # Create a user without expenses
    import sqlite3
    from database.db import get_db
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("No Cat", "nocat@gmail.com", "hash"),
    )
    user_id = cur.lastrowid
    conn.commit()
    cur.close()
    conn.close()
    breakdown = get_category_breakdown(user_id)
    assert breakdown == []

