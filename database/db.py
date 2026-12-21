import os
import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

# Path to SQLite database file (project root, overridable for e.g. Railway volumes)
_DB_PATH = os.path.abspath(
    os.environ.get("SPENDLY_DB_PATH")
    or os.path.join(os.path.dirname(__file__), "..", "spendly.db")
)


def get_db():
    """Return a sqlite3 connection configured for the Spendly app.

    - `row_factory` is set to :class:`sqlite3.Row` so rows behave like dicts.
    - Foreign‑key enforcement is enabled per PRAGMA.
    """
    conn = sqlite3.connect(_DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create `users` and `expenses` tables if they do not already exist."""
    sql = """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        category TEXT NOT NULL,
        date TEXT NOT NULL,
        description TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """
    conn = get_db()
    cur = conn.cursor()
    cur.executescript(sql)
    conn.commit()
    cur.close()
    conn.close()


def insert_user(name, email, password_hash):
    """Insert a new user into the users table.

    Parameters:
    - name (str): The full name of the user.
    - email (str): The user's unique e‑mail address.
    - password_hash (str): Result of ``generate_password_hash``.

    Returns:
    - ``int``: The new user id on success.
    - ``None``: If ``email`` already exists (integrity error).
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, password_hash),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        cur.close()
        conn.close()


def insert_expense(user_id, amount, category, expense_date, description):
    """Insert an expense for a user and return the new expense id."""
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO expenses (user_id, amount, category, date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, amount, category, expense_date, description),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        cur.close()
        conn.close()


def get_user_by_email(email):
    """Retrieve a user row by email.

    Parameters
    ----------
    email : str
        Email address of the user to find.

    Returns
    -------
    sqlite3.Row | None
        The matching row or None if no user exists.
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,),
        )
        row = cur.fetchone()
        return row
    finally:
        cur.close()
        conn.close()


def seed_db():
    """Insert demo data only when the database has no users."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] > 0:
        cur.close()
        conn.close()
        return

    # Demo user data
    demo_name = "Demo User"
    demo_email = "demo@spendly.com"
    demo_password_hash = generate_password_hash("demo123")

    cur.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        (demo_name, demo_email, demo_password_hash),
    )
    user_id = cur.lastrowid

    # Sample expenses – 8 entries covering each category at least once (seed amounts adjusted for test suite)
    categories = [
        "Food",
        "Transport",
        "Bills",
        "Health",
        "Entertainment",
        "Shopping",
        "Other",
        "Food",  # duplicate category to reach 8 items
    ]
    base_date = datetime(2026, 12, 1)
    expenses = []
    for i, category in enumerate(categories):
        expense = (
            user_id,
            [40.00, 30.00, 196.24, 20.00, 15.00, 15.00, 10.00, 20.00][i],  # arbitrary amounts
            category,
            (base_date + timedelta(days=i)).strftime("%Y-%m-%d"),
            f"Sample expense {i + 1}",
        )
        expenses.append(expense)

    cur.executemany(
        "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
        expenses,
    )
    conn.commit()
    cur.close()
    conn.close()

# End of file
