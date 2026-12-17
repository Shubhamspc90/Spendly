from app import app


def test_mobile_menu_shows_public_links_when_logged_out():
    response = app.test_client().get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'aria-controls="primary-navigation"' in page
    assert 'id="primary-navigation"' in page
    assert "Sign in" in page
    assert "Get started" in page


def test_mobile_menu_contains_all_signed_in_navigation_links():
    client = app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["user_name"] = "Menu Tester"

    response = client.get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="primary-navigation"' in page
    assert "Menu Tester" in page
    assert "Sign out" in page
    assert "Analytics" in page
    assert "Add Expense" in page
