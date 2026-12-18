import pytest

from app import app as flask_app
import database.db as db_mod
from database.db import init_db, seed_db, insert_user, insert_expense, get_db
from database.queries import get_expense_by_id, update_expense

# Utility to get demo user id and one of its expenses

def get_demo_user_and_expense(conn):
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email = ?", ("demo@spendly.com",))
    row = cur.fetchone()
    if not row:
        return None, None
    user_id = row["id"]
    cur.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,))
    expense_row = cur.fetchone()
    return user_id, expense_row["id"] if expense_row else None

@pytest.fixture
def client(tmp_path, monkeypatch):
    flask_app.config["TESTING"] = True
    # Point db to temp file
    monkeypatch.setattr(db_mod, "_DB_PATH", str(tmp_path / "edit-expense.db"))
    with flask_app.test_client() as client:
        # Init and seed DB
        init_db()
        seed_db()
        conn = get_db()
        try:
            demo_user_id, demo_expense_id = get_demo_user_and_expense(conn)
        finally:
            conn.close()
        # Create another user for isolation
        other_user_id = insert_user("Other User", "other@example.com", "hashed-pass")
        # Add an expense for the other user
        expense_id = insert_expense(
            other_user_id, 50.0, "Food", "2026-12-31", "Test expense"
        )
        yield client, demo_user_id, demo_expense_id, other_user_id, expense_id

# --- Query helper tests ---

def test_get_expense_by_id_valid(client):
    _, demo_user_id, demo_expense_id, _, _ = client
    expense = get_expense_by_id(demo_expense_id, demo_user_id)
    assert expense is not None
    assert expense["id"] == demo_expense_id
    assert expense["category"] == "Food"

def test_get_expense_by_id_invalid_owner(client):
    _, demo_user_id, _, other_user_id, expense_id = client
    expense = get_expense_by_id(expense_id, demo_user_id)
    assert expense is None

# --- Route tests ---

def test_edit_expense_get_authenticated(client):
    test_client, demo_user_id, demo_expense_id, _, _ = client
    # Login as demo user
    res = test_client.post(
        "/login",
        data={"email": "demo@spendly.com", "password": "demo123"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    # Get edit form
    res = test_client.get(f"/expenses/{demo_expense_id}/edit")
    assert res.status_code == 200
    data = res.get_data(as_text=True)
    assert "Edit Expense" in data
    assert f"action=\"/expenses/{demo_expense_id}/edit\"" in data

def test_edit_expense_post_success(client):
    test_client, demo_user_id, demo_expense_id, _, _ = client
    # Login
    test_client.post(
        "/login",
        data={"email": "demo@spendly.com", "password": "demo123"},
    )
    # Retrieve CSRF token
    res = test_client.get(f"/expenses/{demo_expense_id}/edit")
    with test_client.session_transaction() as sess:
        csrf_token = sess.get("expense_csrf_token")
    # Submit updated data
    res = test_client.post(
        f"/expenses/{demo_expense_id}/edit",
        data={
            "csrf_token": csrf_token,
            "amount": "80.00",
            "category": "Food",
            "date": "2026-12-31",
            "description": "Updated description",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    # Verify DB updated
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT amount, description FROM expenses WHERE id = ?", (demo_expense_id,)
        ).fetchone()
    finally:
        conn.close()
    assert float(row["amount"]) == 80.0
    assert row["description"] == "Updated description"

# Additional edge case tests omitted for brevity
