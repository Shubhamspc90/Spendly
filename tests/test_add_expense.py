import pytest

from app import app
import database.db as db_module
from database.db import init_db, insert_user


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "_DB_PATH", str(tmp_path / "add-expense.db"))
    init_db()
    user_id = insert_user("Expense Tester", "expense@example.com", "hashed-password")

    with app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user_id"] = user_id
            session["user_name"] = "Expense Tester"
            session["user_email"] = "expense@example.com"
        yield test_client, user_id


def _csrf_token(client):
    client.get("/expenses/add")
    with client.session_transaction() as session:
        return session["expense_csrf_token"]


def test_add_expense_form_requires_authentication():
    response = app.test_client().get("/expenses/add")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_unauthenticated_submission_is_redirected_without_inserting():
    response = app.test_client().post(
        "/expenses/add",
        data={"amount": "25.00", "category": "Food", "date": "2026-12-17"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_valid_submission_saves_expense_for_logged_in_user(client):
    test_client, user_id = client
    form_response = test_client.get("/expenses/add")
    assert form_response.status_code == 200
    assert b'name="csrf_token"' in form_response.data

    with test_client.session_transaction() as session:
        csrf_token = session["expense_csrf_token"]
    response = test_client.post(
        "/expenses/add",
        data={
            "csrf_token": csrf_token,
            "amount": "125.50",
            "category": "Food",
            "date": "2026-12-17",
            "description": "Lunch",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT user_id, amount, category, date, description FROM expenses"
        ).fetchone()
    finally:
        conn.close()
    assert tuple(row) == (user_id, 125.5, "Food", "2026-12-17", "Lunch")


@pytest.mark.parametrize(
    ("field", "value", "expected_error"),
    [
        ("amount", "0", "Enter an amount greater than zero."),
        ("amount", "-4.50", "Enter an amount greater than zero."),
        ("amount", "1.234", "Amount can have no more than two decimal places."),
        (
            "amount",
            "123456789012345678901234567890.123",
            "Amount can have no more than two decimal places.",
        ),
        ("amount", "NaN", "Enter an amount greater than zero."),
        ("amount", "1e9999", "Enter an amount greater than zero."),
        ("category", "Unknown", "Choose a valid expense category."),
        ("date", "2026-02-30", "Enter a valid expense date."),
        ("description", "x" * 501, "Description must be 500 characters or fewer."),
    ],
)
def test_invalid_expense_input_is_rejected(client, field, value, expected_error):
    test_client, _ = client
    form_data = {
        "csrf_token": _csrf_token(test_client),
        "amount": "25.00",
        "category": "Food",
        "date": "2026-12-17",
        "description": "",
    }
    form_data[field] = value

    response = test_client.post("/expenses/add", data=form_data)
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert expected_error in page
    conn = db_module.get_db()
    try:
        assert conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0
    finally:
        conn.close()


def test_submission_requires_a_valid_csrf_token(client):
    test_client, _ = client
    response = test_client.post(
        "/expenses/add",
        data={
            "amount": "25.00",
            "category": "Food",
            "date": "2026-12-17",
        },
    )

    assert response.status_code == 400
    conn = db_module.get_db()
    try:
        assert conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0
    finally:
        conn.close()
