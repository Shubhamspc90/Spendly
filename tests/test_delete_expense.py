import pytest

from app import app as flask_app
import database.db as db_mod
from database.db import init_db, seed_db, insert_user, insert_expense, get_db
from database.queries import delete_expense_by_id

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
    monkeypatch.setattr(db_mod, "_DB_PATH", str(tmp_path / "delete-expense.db"))
    with flask_app.test_client() as client:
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
        other_expense_id = insert_expense(
            other_user_id, 50.0, "Food", "2026-12-31", "Other user's expense"
        )
        yield client, demo_user_id, demo_expense_id, other_user_id, other_expense_id


def login_demo(test_client):
    login_res = test_client.post(
        "/login",
        data={"email": "demo@spendly.com", "password": "demo123"},
    )
    assert login_res.status_code == 302
    test_client.get("/profile")
    with test_client.session_transaction() as sess:
        csrf_token = sess.get("expense_csrf_token")
    assert csrf_token
    return csrf_token


def expense_exists(expense_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()
    return row is not None


# --- Query helper tests ---

def test_delete_expense_by_id_owner_deletes_row(client):
    _, demo_user_id, demo_expense_id, _, _ = client
    assert delete_expense_by_id(demo_expense_id, demo_user_id) is True
    assert not expense_exists(demo_expense_id)


def test_delete_expense_by_id_foreign_user_leaves_row(client):
    _, demo_user_id, demo_expense_id, _, other_expense_id = client
    assert delete_expense_by_id(other_expense_id, demo_user_id) is False
    assert expense_exists(other_expense_id)


def test_delete_expense_by_id_unknown_id_returns_false(client):
    _, demo_user_id, _, _, _ = client
    assert delete_expense_by_id(999999, demo_user_id) is False


# --- Route tests ---

def test_delete_expense_get_returns_405(client):
    _, _, demo_expense_id, _, _ = client
    res = flask_app.test_client().get(f"/expenses/{demo_expense_id}/delete")
    assert res.status_code == 405


def test_delete_expense_unauthenticated_redirects_to_login(client):
    test_client, _, demo_expense_id, _, _ = client
    res = test_client.post(
        f"/expenses/{demo_expense_id}/delete",
        data={"csrf_token": "whatever"},
    )
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/login")
    assert expense_exists(demo_expense_id)


def test_delete_expense_missing_csrf_token_returns_400(client):
    test_client, _, demo_expense_id, _, _ = client
    login_demo(test_client)
    res = test_client.post(f"/expenses/{demo_expense_id}/delete", data={})
    assert res.status_code == 400
    res = test_client.post(
        f"/expenses/{demo_expense_id}/delete",
        data={"csrf_token": "invalid-token"},
    )
    assert res.status_code == 400
    assert expense_exists(demo_expense_id)


def test_delete_expense_unknown_id_returns_404(client):
    test_client, _, _, _, _ = client
    csrf_token = login_demo(test_client)
    res = test_client.post(
        "/expenses/999999/delete",
        data={"csrf_token": csrf_token},
    )
    assert res.status_code == 404


def test_delete_expense_other_users_expense_returns_404(client):
    test_client, _, _, _, other_expense_id = client
    csrf_token = login_demo(test_client)
    res = test_client.post(
        f"/expenses/{other_expense_id}/delete",
        data={"csrf_token": csrf_token},
    )
    assert res.status_code == 404
    assert expense_exists(other_expense_id)


def test_delete_expense_own_expense_succeeds(client):
    test_client, demo_user_id, demo_expense_id, _, _ = client
    csrf_token = login_demo(test_client)
    res = test_client.post(
        f"/expenses/{demo_expense_id}/delete",
        data={"csrf_token": csrf_token},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert not expense_exists(demo_expense_id)
    data = res.get_data(as_text=True)
    assert "Expense deleted successfully." in data


def test_profile_page_contains_delete_form(client):
    test_client, _, demo_expense_id, _, _ = client
    csrf_token = login_demo(test_client)
    res = test_client.get("/profile")
    assert res.status_code == 200
    data = res.get_data(as_text=True)
    assert f'action="/expenses/{demo_expense_id}/delete"' in data
    assert 'name="csrf_token"' in data
    assert "data-confirm" in data
    assert 'type="submit"' in data
