import calendar
import datetime
import os
import re
import secrets

from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

# Database helpers
from database.db import init_db, seed_db, insert_user, get_user_by_email
# Query helpers for the profile page
from database.queries import (
    get_user_by_id,
    get_summary_stats,
    get_recent_transactions,
    get_category_breakdown,
)

app = Flask(__name__)
# Set FLASK_SECRET_KEY in deployments so sessions remain valid across restarts.
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)


def _subtract_months(value: datetime.date, months: int) -> datetime.date:
    month_index = value.year * 12 + value.month - 1 - months
    year, month_index = divmod(month_index, 12)
    month = month_index + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day)


def _parse_filter_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed_date = datetime.datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None
    return value if parsed_date.isoformat() == value else None


def _build_date_presets(
    date_from: str | None,
    date_to: str | None,
) -> list[dict[str, str | bool | None]]:
    today = datetime.date.today()
    today_iso = today.isoformat()
    presets = [
        {
            "label": "This Month",
            "date_from": today.replace(day=1).isoformat(),
            "date_to": today_iso,
        },
        {
            "label": "Last 3 Months",
            "date_from": _subtract_months(today, 3).isoformat(),
            "date_to": today_iso,
        },
        {
            "label": "Last 6 Months",
            "date_from": _subtract_months(today, 6).isoformat(),
            "date_to": today_iso,
        },
        {"label": "All Time", "date_from": None, "date_to": None},
    ]
    for preset in presets:
        preset["active"] = (
            preset["date_from"] == date_from and preset["date_to"] == date_to
        )
    return presets


# ------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------

@app.route("/")
def landing():
    return render_template("landing.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    """Handle user registration.

    GET  → render the registration form.
    POST → validate input, hash the password and try to insert a new user.
    Duplicate ``email`` attempts are caught and result in an error message.
    """
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not name:
            return render_template("register.html", error="Name is required.")
        if not re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", email):
            return render_template("register.html", error="Invalid email format.")
        if len(password) < 8 or not password.strip():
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
        password = request.form.get("password", "")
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

    user_id = session["user_id"]
    user = get_user_by_id(user_id)
    if not user:
        return redirect(url_for("login"))
    try:
        created_at = datetime.datetime.strptime(user["created_at"], "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        member_since = "Unknown"
    else:
        member_since = created_at.strftime("%B %Y")

    user_info = {
        "name": user["name"],
        "email": user["email"],
        "member_since": member_since,
    }

    date_from = _parse_filter_date(request.args.get("date_from"))
    date_to = _parse_filter_date(request.args.get("date_to"))

    if not date_from or not date_to:
        date_from = date_to = None
    elif date_from > date_to:
        flash("Start date must be before end date.", "error")
        date_from = date_to = None

    summary = get_summary_stats(user_id, date_from, date_to)
    if summary.get("top_category") == "---" or summary.get("top_category") is None:
        summary["top_category"] = "—"

    recent_transactions = get_recent_transactions(
        user_id, limit=10, date_from=date_from, date_to=date_to
    )
    category_breakdown = get_category_breakdown(user_id, date_from, date_to)

    return render_template(
        "profile.html",
        user_info=user_info,
        summary=summary,
        recent_transactions=recent_transactions,
        category_breakdown=category_breakdown,
        date_from=date_from,
        date_to=date_to,
        date_presets=_build_date_presets(date_from, date_to),
    )

@app.route("/terms")
def terms():
    return render_template("terms.html")

@app.route("/privacy")
def privacy():
    return render_template("privacy.html")

# ------------------------------------------------------------------
# Placeholder routes (students will implement these)
# ------------------------------------------------------------------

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


@app.route("/analytics")
def analytics():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template("analytics.html")


if __name__ == "__main__":
    with app.app_context():
        init_db()
        seed_db()
    app.run(debug=True, port=5001)
