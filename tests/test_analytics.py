from app import app


def test_analytics_redirects_unauthenticated_user_to_login():
    response = app.test_client().get("/analytics")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_analytics_renders_for_authenticated_user():
    client = app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["user_name"] = "Analytics Tester"

    response = client.get("/analytics")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Analytics coming soon" in page
    assert "Analytics Tester" in page
    assert "css/analytics.css" in page
