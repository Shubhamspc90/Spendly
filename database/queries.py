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


def get_summary_stats(user_id: int) -> Dict:
    """Return summary statistics for a user's expenses.

    Returns a dict with keys:

    * ``total_spent`` → float, sum of amounts
    * ``transaction_count`` → int
    * ``top_category`` → str; ``"—"`` (em dash) when no expenses.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT total, count, top_category FROM (
                SELECT SUM(amount) AS total,
                       COUNT(*) AS count,
                       category AS top_category,
                       SUM(amount) AS cat_total
                FROM expenses
                WHERE user_id = ?
                GROUP BY category
                ORDER BY cat_total DESC
                LIMIT 1
            )
            """,
            (user_id,),
        )
        row = cur.fetchone()
        if row is None:
            return {
                "total_spent": 0.0,
                "transaction_count": 0,
                "top_category": "—",
            }
        return {
            "total_spent": round(row["total"], 2),
            "transaction_count": row["count"],
            "top_category": row["top_category"],
        }
    finally:
        conn.close()


def get_recent_transactions(user_id: int, limit: int = 10) -> List[Dict]:
    """Return a list of the *limit* most recent transactions for *user_id*.

    Each item contains ``date`` (formatted as ``%b %d, %Y``), ``description``,
    ``category`` and ``amount``.
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT date, description, category, amount FROM expenses "
            "WHERE user_id = ? "
            "ORDER BY date DESC, id DESC "
            "LIMIT ?",
            (user_id, limit),
        )
        rows = cur.fetchall()
        txns: List[Dict] = []
        for row in rows:
            try:
                dt = datetime.datetime.strptime(row["date"], "%Y-%m-%d")
                date_str = dt.strftime("%b %d, %Y")
            except Exception:
                date_str = row["date"]
            txns.append(
                {
                    "date": date_str,
                    "description": row["description"],
                    "category": row["category"],
                    "amount": round(row["amount"], 2),
                }
            )
        return txns
    finally:
        conn.close()


def get_category_breakdown(user_id: int) -> List[Dict]:
    """Return breakdown of expenses by category.

    The list is ordered by ``total`` descending and each entry contains
    ``category``, ``total`` and ``pct`` (int, rounded, sums to 100).
    """
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT category, SUM(amount) AS total FROM expenses "
            "WHERE user_id = ? "
            "GROUP BY category "
            "ORDER BY total DESC",
            (user_id,),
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

"""END of queries module.
"""
