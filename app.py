import calendar
import datetime
import hmac
import math
import os
import re
import secrets
from decimal import Decimal, InvalidOperation

from flask import Flask, abort, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

# Database helpers
from database.db import init_db, seed_db, insert_user, insert_expense, get_user_by_email
# Query helpers for the profile page
from database.queries import (
    get_category_breakdown,
    get_user_by_id,
    get_summary_stats,
    get_recent_transactions,
    get_expense_by_id,
    update_expense,
    delete_expense_by_id,
)

app = Flask(__name__)
# Set FLASK_SECRET_KEY in deployments so sessions remain valid across restarts.
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
EXPENSE_CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)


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


def _has_more_than_two_decimal_places(value: Decimal) -> bool:
    decimal_value = value.as_tuple()
    decimal_places = max(0, -decimal_value.exponent)
    for digit in reversed(decimal_value.digits):
        if decimal_places == 0 or digit != 0:
            break
        decimal_places -= 1
    return decimal_places > 2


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
    csrf_token = session.setdefault("expense_csrf_token", secrets.token_urlsafe(32))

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
        csrf_token=csrf_token,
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

@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    csrf_token = session.setdefault("expense_csrf_token", secrets.token_urlsafe(32))
    form_data = {
        "amount": "",
        "category": "",
        "date": "",
        "description": "",
    }

    if request.method == "POST":
        submitted_token = request.form.get("csrf_token", "")
        if not hmac.compare_digest(csrf_token, submitted_token):
            abort(400, description="Invalid form submission. Refresh and try again.")

        form_data = {
            "amount": (request.form.get("amount") or "").strip(),
            "category": (request.form.get("category") or "").strip(),
            "date": (request.form.get("date") or "").strip(),
            "description": (request.form.get("description") or "").strip(),
        }

        try:
            amount = Decimal(form_data["amount"])
            amount_value = float(amount)
        except (InvalidOperation, OverflowError, ValueError):
            amount = None
            amount_value = None

        if (
            amount is None
            or not amount.is_finite()
            or amount <= 0
            or amount_value is None
            or not math.isfinite(amount_value)
        ):
            error = "Enter an amount greater than zero."
        elif _has_more_than_two_decimal_places(amount):
            error = "Amount can have no more than two decimal places."
        elif form_data["category"] not in EXPENSE_CATEGORIES:
            error = "Choose a valid expense category."
        else:
            try:
                parsed_date = datetime.date.fromisoformat(form_data["date"])
            except ValueError:
                error = "Enter a valid expense date."
            else:
                if parsed_date.isoformat() != form_data["date"]:
                    error = "Enter a valid expense date."
                elif len(form_data["description"]) > 500:
                    error = "Description must be 500 characters or fewer."
                else:
                    insert_expense(
                        session["user_id"],
                        amount_value,
                        form_data["category"],
                        form_data["date"],
                        form_data["description"] or None,
                    )
                    session.pop("expense_csrf_token", None)
                    flash("Expense added successfully.", "success")
                    return redirect(url_for("profile"))

        return render_template(
            "add_expense.html",
            categories=EXPENSE_CATEGORIES,
            csrf_token=csrf_token,
            form_data=form_data,
            error=error,
        )

    return render_template(
        "add_expense.html",
        categories=EXPENSE_CATEGORIES,
        csrf_token=csrf_token,
        form_data=form_data,
    )

@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))
    user_id = session["user_id"]
    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)
    csrf_token = session.setdefault("expense_csrf_token", secrets.token_urlsafe(32))
    if request.method == "POST":
        submitted_token = request.form.get("csrf_token", "")
        if not hmac.compare_digest(csrf_token, submitted_token):
            abort(400, description="Invalid form submission. Refresh and try again.")
        form_data = {
            "amount": (request.form.get("amount") or "").strip(),
            "category": (request.form.get("category") or "").strip(),
            "date": (request.form.get("date") or "").strip(),
            "description": (request.form.get("description") or "").strip(),
        }
        try:
            amount = Decimal(form_data["amount"])
            amount_value = float(amount)
        except (InvalidOperation, OverflowError, ValueError):
            amount = None
            amount_value = None
        if (
            amount is None
            or not amount.is_finite()
            or amount <= 0
            or amount_value is None
            or not math.isfinite(amount_value)
        ):
            error = "Enter an amount greater than zero."
        elif _has_more_than_two_decimal_places(amount):
            error = "Amount can have no more than two decimal places."
        elif form_data["category"] not in EXPENSE_CATEGORIES:
            error = "Choose a valid expense category."
        else:
            try:
                parsed_date = datetime.date.fromisoformat(form_data["date"])
            except ValueError:
                error = "Enter a valid expense date."
            else:
                if parsed_date.isoformat() != form_data["date"]:
                    error = "Enter a valid expense date."
                elif len(form_data["description"]) > 200:
                    error = "Description must be 200 characters or fewer."
                else:
                    update_expense(
                        id,
                        user_id,
                        amount_value,
                        form_data["category"],
                        form_data["date"],
                        form_data["description"] or None,
                    )
                    session.pop("expense_csrf_token", None)
                    return redirect(url_for("profile"))
        return render_template(
            "edit_expense.html",
            expense=expense,
            error=error,
            csrf_token=csrf_token,
            form_data=form_data,
            categories=EXPENSE_CATEGORIES,
        )
    form_data = {
        "amount": expense["amount"] if expense["amount"] is not None else "",
        "category": expense["category"],
        "date": expense["date"],
        "description": expense["description"] or "",
    }
    return render_template(
        "edit_expense.html",
        expense=expense,
        csrf_token=csrf_token,
        form_data=form_data,
        categories=EXPENSE_CATEGORIES,
    )

@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))
    user_id = session["user_id"]
    csrf_token = session.setdefault("expense_csrf_token", secrets.token_urlsafe(32))
    submitted_token = request.form.get("csrf_token", "")
    if not hmac.compare_digest(csrf_token, submitted_token):
        abort(400, description="Invalid form submission. Refresh and try again.")
    if not delete_expense_by_id(id, user_id):
        abort(404)
    session.pop("expense_csrf_token", None)
    flash("Expense deleted successfully.", "success")
    return redirect(url_for("profile"))


@app.route("/analytics")
def analytics():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template("analytics.html")


if __name__ == "__main__":
    with app.app_context():
        init_db()
        if os.getenv("SEED_DB", "1") == "1":
            seed_db()
    port = int(os.getenv("PORT", 5001))
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
