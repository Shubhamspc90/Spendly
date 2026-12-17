import os
import pytest
from app import app
from werkzeug.security import check_password_hash
import database.db as db_module

# Keep the original database path to restore after tests
_ORIGINAL_DB_PATH = db_module._DB_PATH

@pytest.fixture(autouse=True)
def use_temp_db(tmpdir):
    """Patch the database path to a temporary file for each test run."""
    temp_db_path = os.path.join(tmpdir, "temp.db")
    db_module._DB_PATH = temp_db_path
    # Initialize the schema using the real init_db function
    db_module.init_db()
    yield
    # Clean up: restore original path and delete temp file
    db_module._DB_PATH = _ORIGINAL_DB_PATH
    if os.path.exists(temp_db_path):
        os.remove(temp_db_path)

@pytest.fixture
def client():
    return app.test_client()

def test_register_success(client):
    """Test that a new user can successfully register and is redirected."""
    response = client.post(
        "/register",
        data={
            "name": "Shubham Chauhan",
            "email": "shubham123@example.com",
            "password": "strongpw",
            "confirm_password": "strongpw",
        },
        follow_redirects=True,
    )
    # Expect to be redirected to login page, which returns a 200 status
    assert response.status_code == 200
    assert b"Sign in" in response.data

    # Verify user stored in database
    conn = db_module.get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = ?", ("shubham123@example.com",))
    user = cur.fetchone()
    assert user is not None
    assert user["name"] == "Shubham Chauhan"
    # Password should be hashed correctly
    assert check_password_hash(user["password_hash"], "strongpw")
    cur.close()
    conn.close()

def test_login_redirects_to_profile(client):
    client.post(
        "/register",
        data={
            "name": "Shubham Chauhan",
            "email": "shubham123@example.com",
            "password": "strongpw",
            "confirm_password": "strongpw",
        },
    )

    response = client.post(
        "/login",
        data={"email": "shubham123@example.com", "password": "strongpw"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")

    profile_response = client.get(response.headers["Location"])
    page = profile_response.get_data(as_text=True)
    assert profile_response.status_code == 200
    assert "SC" in page
    assert "₹0.00" in page
    assert "No expenses have been added yet." in page
    assert "Dec 05, 2026" not in page
    assert "Category Breakdown" not in page

def test_duplicate_email(client):
    """Attempt to register a user with an email that already exists."""
    # First registration
    client.post(
        "/register",
        data={
            "name": "Bob",
            "email": "bob@example.com",
            "password": "secret123",
            "confirm_password": "secret123",
        },
        follow_redirects=True,
    )
    # Second registration with same email
    response = client.post(
        "/register",
        data={
            "name": "Bobby",
            "email": "bob@example.com",
            "password": "another123",
            "confirm_password": "another123",
        },
        follow_redirects=True,
    )
    # Should still be on register page with an error message
    assert b"Email already registered" in response.data
    assert b"Create your account" in response.data
    # Ensure only one user in the table
    conn = db_module.get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users WHERE email = ?", ("bob@example.com",))
    count = cur.fetchone()[0]
    assert count == 1
    cur.close()
    conn.close()

def test_registration_rejects_blank_name(client):
    response = client.post(
        "/register",
        data={
            "name": "   ",
            "email": "blank@example.com",
            "password": "strongpw",
            "confirm_password": "strongpw",
        },
    )

    assert response.status_code == 200
    assert b"Name is required." in response.data
    assert db_module.get_user_by_email("blank@example.com") is None

def test_registration_rejects_whitespace_only_password(client):
    response = client.post(
        "/register",
        data={
            "name": "Whitespace Password",
            "email": "spaces-only@example.com",
            "password": "        ",
            "confirm_password": "        ",
        },
    )

    assert response.status_code == 200
    assert b"Password must be at least 8 characters." in response.data
    assert db_module.get_user_by_email("spaces-only@example.com") is None

def test_login_rejects_invalid_password_without_creating_session(client):
    client.post(
        "/register",
        data={
            "name": "Login Tester",
            "email": "login@example.com",
            "password": "strongpw",
            "confirm_password": "strongpw",
        },
    )

    response = client.post(
        "/login",
        data={"email": "login@example.com", "password": "wrongpass"},
    )

    assert response.status_code == 200
    assert b"Invalid email or password." in response.data
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_logout_clears_authenticated_session(client):
    client.post(
        "/register",
        data={
            "name": "Logout Tester",
            "email": "logout@example.com",
            "password": "strongpw",
            "confirm_password": "strongpw",
        },
    )
    client.post(
        "/login",
        data={"email": "logout@example.com", "password": "strongpw"},
    )

    response = client.get("/logout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_registration_preserves_password_whitespace(client):
    password = " strongpw "
    client.post(
        "/register",
        data={
            "name": "Whitespace Tester",
            "email": "spaces@example.com",
            "password": password,
            "confirm_password": password,
        },
    )

    response = client.post(
        "/login",
        data={"email": "spaces@example.com", "password": password},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
