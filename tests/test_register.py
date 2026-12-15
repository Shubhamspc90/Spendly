import os
import tempfile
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
    assert "₹1,234.56" in page
    assert "Dec 05, 2026" in page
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
