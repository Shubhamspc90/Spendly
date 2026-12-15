from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database.db import init_db, seed_db, insert_user, get_user_by_email
import os

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'dev-secret')

# New import for email validation
import re

# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    """Handle user registration.

    GET  → render the registration form.
    POST → validate input, hash the password and try to insert a new user.
    Duplicate ``email`` attempts are caught and result in the form being
    re‑rendered with an appropriate error message.
    """
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = (request.form.get("password") or "").strip()
        confirm_password = (request.form.get("confirm_password") or "").strip()

        if not re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", email):
            return render_template("register.html", error="Invalid email format.")
        if len(password) < 8:
            return render_template("register.html", error="Password must be at least 8 characters.")
        if password != confirm_password:
            return render_template("register.html", error="Passwords do not match.")

        password_hash = generate_password_hash(password)
        user_id = insert_user(name, email, password_hash)
        if user_id is None:
            # An IntegrityError indicates a duplicate email.
            return render_template("register.html", error="Email already registered.")

        # Successful registration → redirect to login page.
        return redirect(url_for("login"))

    # GET request
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        if not email or not password:
            flash("Invalid email or password.")
            return render_template("login.html")
        user = get_user_by_email(email)
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.")
            return render_template("login.html")
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        return redirect(url_for("profile"))
    return render_template("login.html")

@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    user_info = {
        "name": session.get("user_name", "Demo User"),
        "email": session.get("user_email", "demo@spendly.com"),
        "member_since": "January 2022"
    }
    summary = {
        "total_spent": 1234.56,
        "transaction_count": 27,
        "top_category": "Food"
    }
    recent_transactions = [
        {"date": "Dec 05, 2026", "description": "Supermarket groceries", "category": "Food", "amount": 54.23},
        {"date": "Dec 04, 2026", "description": "Bus fare", "category": "Transport", "amount": 2.50},
        {"date": "Dec 03, 2026", "description": "Electricity bill", "category": "Bills", "amount": 75.80}
    ]
    category_breakdown = [
        {"category": "Food", "total": 300.00},
        {"category": "Transport", "total": 50.00},
        {"category": "Bills", "total": 120.00}
    ]
    return render_template(
        "profile.html",
        user_info=user_info,
        summary=summary,
        recent_transactions=recent_transactions,
        category_breakdown=category_breakdown
    )
@app.route("/terms")
def terms():
    return render_template("terms.html")

@app.route("/privacy")
def privacy():
    return render_template("privacy.html")

# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"

@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"

@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"

if __name__ == "__main__":
    with app.app_context():
        init_db()
        seed_db()
    app.run(debug=True, port=5001)
