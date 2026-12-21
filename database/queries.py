"""Utility functions for querying the Spendly SQLite database.

This module contains pure‑Python helper functions that encapsulate the
SQL required for the profile page.  All functions use the
``database.db.get_db`` helper to obtain a connection and close the
connection before returning.

The API mirrors the spec in
``.claude/specs/05-backend-routes-for-profile-page.md``.
"""

from __future__ import annotations

import datetime
from typing import Dict, List, Tuple

from database.db import get_db

# --------------------------------------------------------------------------
# Public functions
# --------------------------------------------------------------------------

def _format_expense_date(value: str | None) -> str:
    if value is None:
        return "Unknown"
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").strftime("%b %d, %Y")
    except ValueError:
        return value


def _date_range_clause(
    date_from: str | None,
    date_to: str | None,
) -> tuple[str, list[str]]:
    if date_from is None or date_to is None:
        return "", []
    return " AND date BETWEEN ? AND ?", [date_from, date_to]


def get_user_by_id(user_id: int) -> Dict | None:
    """Return user information for *user_id*.

    The returned mapping contains the keys ``name``, ``email`` and
    ``created_at`` as strings.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "created_at": row["created_at"],
        }
    finally:
        conn.close()

def get_summary_stats(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> Dict:
    """Return summary statistics for a user's expenses.

    The summary includes the total amount spent, transaction count and top
    category. When both date bounds are provided, only expenses in that
    inclusive range are included.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        date_clause, date_params = _date_range_clause(date_from, date_to)
        # Total spent and transaction count across all expenses
        cur.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total_spent, COUNT(*) AS transaction_count "
            "FROM expenses WHERE user_id = ?" + date_clause,
            (user_id, *date_params),
        )
        total_row = cur.fetchone()
        total_spent = round(total_row["total_spent"], 2)
        transaction_count = total_row["transaction_count"]

        # Category with the highest total expenditure
        cur.execute(
            """
            SELECT category
            FROM expenses
            WHERE user_id = ?
            """ + date_clause + """
            GROUP BY category
            ORDER BY SUM(amount) DESC
            LIMIT 1
            """,
            (user_id, *date_params),
        )
        top_category_row = cur.fetchone()
        top_category = top_category_row["category"] if top_category_row else "—"

        return {
            "total_spent": total_spent,
            "transaction_count": transaction_count,
            "top_category": top_category,
        }
    finally:
        conn.close()

def get_recent_transactions(
    user_id: int,
    limit: int = 10,
    date_from: str | None = None,
    date_to: str | None = None,
) -> List[Dict]:
    """Return a list of the *limit* most recent transactions for *user_id*.

    Each item contains ``id`` (int), ``date`` (formatted as ``%b %d, %Y``), ``description``,
    ``category`` and ``amount``. Optional date bounds are inclusive.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        date_clause, date_params = _date_range_clause(date_from, date_to)
        cur.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            "WHERE user_id = ?" + date_clause + " "
            "ORDER BY date DESC, id DESC "
            "LIMIT ?",
            (user_id, *date_params, limit),
        )
        rows = cur.fetchall()
        txns: List[Dict] = []
        for row in rows:
            txns.append(
                {
                    "id": row["id"],
                    "date": _format_expense_date(row["date"]),
                    "description": row["description"],
                    "category": row["category"],
                    "amount": round(row["amount"], 2),
                }
            )
        return txns
    finally:
        conn.close()

def get_category_breakdown(
    user_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
) -> List[Dict]:
    """Return breakdown of expenses by category.

    The list is ordered by ``total`` descending and each entry contains
    ``category``, ``total`` and ``pct`` (int, rounded, sums to 100). Optional
    date bounds limit which expenses are included.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        date_clause, date_params = _date_range_clause(date_from, date_to)
        cur.execute(
            "SELECT category, SUM(amount) AS total FROM expenses "
            "WHERE user_id = ?" + date_clause + " "
            "GROUP BY category "
            "ORDER BY total DESC",
            (user_id, *date_params),
        )
        rows = cur.fetchall()
        if not rows:
            return []
        total_sum = sum(row["total"] for row in rows)
        if total_sum == 0:
            return []
        data: List[Tuple[str, float]] = [(row["category"], row["total"]) for row in rows]
        breakdown: List[Dict] = []
        pct_sum = 0
        for _, (cat, amt) in enumerate(data):
            pct = int(round((amt / total_sum) * 100))
            pct_sum += pct
            breakdown.append({"category": cat, "total": round(amt, 2), "pct": pct})
        if pct_sum != 100:
            diff = 100 - pct_sum
            largest_idx = max(range(len(breakdown)), key=lambda i: breakdown[i]["total"])
            breakdown[largest_idx]["pct"] += diff
        return breakdown
    finally:
        conn.close()

def get_expense_by_id(expense_id: int, user_id: int):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, user_id, amount, category, date, description FROM expenses "
            "WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        )
        row = cur.fetchone()
        return row
    finally:
        conn.close()


def update_expense(expense_id: int, user_id: int, amount: float, category: str, date: str, description: str | None):
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
            "WHERE id = ? AND user_id = ?",
            (amount, category, date, description, expense_id, user_id),
        )
        conn.commit()
    finally:
        conn.close()

def delete_expense_by_id(expense_id: int, user_id: int) -> bool:
    """Delete *expense_id* if it belongs to *user_id*; return True if a row was deleted."""
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()

    """END of queries module.
"""
