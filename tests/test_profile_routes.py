import pytest
from app import app as flask_app
import database.db as db_module

# Use Flask's test client via pytest fixture
@pytest.fixture
def client(tmp_path, monkeypatch):
    flask_app.config["TESTING"] = True
    monkeypatch.setattr(db_module, "_DB_PATH", str(tmp_path / "profile-routes.db"))
    with flask_app.test_client() as client:
        # Ensure database is seeded
        from database.db import init_db, seed_db
        init_db()
        seed_db()
        yield client

def test_profile_unauthenticated_redirect(client):
    response = client.get("/profile", follow_redirects=False)
    assert response.status_code == 302
    # Should redirect to /login
    assert response.headers["Location"].endswith("/login")

def test_profile_authenticated_demo_user(client):
    # Login as demo user
    response = client.post(
        "/login",
        data={"email": "demo@spendly.com", "password": "demo123"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    data = response.data.decode("utf-8")
    assert "Demo User" in data
    assert "demo@spendly.com" in data
    assert "₹" in data
    # Total spent
    assert "₹346.24" in data
    # Transaction count
    assert "8" in data
    # Top category
    assert "Bills" in data
    # Category breakdown list items
    # Count 7 category tags, some may be repeated
    assert data.count("category-") >= 7
    assert "Category Breakdown" in data
    assert "₹196.24" in data


def test_profile_new_user_no_expenses(client):
    # Register a fresh user
    resp = client.post(
        "/register",
        data={
            "name": "New User",
            "email": "newuser@example.com",
            "password": "password123",
            "confirm_password": "password123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    # Login as new user
    resp = client.post(
        "/login",
        data={"email": "newuser@example.com", "password": "password123"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    # Visit profile
    resp = client.get("/profile")
    data = resp.data.decode("utf-8")
    # Should show zero spent and zero transactions
    assert "₹0.00" in data
    assert "0" in data  # transaction count may also be 0
    # Category breakdown should be empty; no category tags
    assert data.count("category-") == 0

