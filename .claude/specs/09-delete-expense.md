# Spec: Delete Expense

## Overview

Adds the ability for a logged-in user to permanently delete one of their own expenses from the profile dashboard. This is Step 9 of the Spendly roadmap and completes the expense lifecycle (add → edit → delete) on the profile transactions table. Each row's Actions cell gains a "Delete" button; clicking it asks for confirmation, then a POST to `/expenses/<int:id>/delete` removes the row from the `expenses` table (scoped to the session user) and redirects back to the profile with a success flash. Because deletion is destructive and irreversible, the route is POST-only and CSRF-protected instead of a bare GET link — a GET link could be triggered by any page embedding an image or URL.

## Depends on

- Step 1 — Database setup (users, expenses tables, `get_db()`)
- Step 3 — Login/logout (session-based `user_id` and protected-route pattern)
- Step 5 — Backend routes for the profile page (`get_recent_transactions` must return expense `id`s — already implemented)
- Step 8 — Edit expense (established the 404-on-not-owned pattern and the Actions column in `profile.html`)

## Routes

| Method | Path | Description | Access |
|---|---|---|---|
| POST | `/expenses/<int:id>/delete` | Delete the expense owned by the session user, flash a confirmation, redirect to profile | Logged-in only |

- The existing GET stub is replaced: the route is registered as `methods=["POST"]` only, so a plain GET to the URL returns 405.
- No other new routes.

## Database changes

No database changes — the schema is unchanged. A new `DELETE` helper is added to `database/queries.py`, following the patterns of `update_expense` / `get_expense_by_id` (per-call connection from `get_db()`, `PRAGMA foreign_keys = ON` already applied there, commit + close in `finally`).

## Templates

**Create:** none

**Modify:**
- `templates/profile.html` — inside the existing Actions cell (which currently holds only the Edit link), add a "Delete" button as a small inline `<form method="POST">` targeting the delete route, containing the hidden CSRF token and using `url_for("delete_expense", id=txn.id)`. A JS `confirm()` dialog (`data-confirm` attribute, wired in `static/js/main.js`) guards the submission.

## Files to change

- `app.py` — replace the `delete_expense` stub with the real POST route (session check, CSRF validation, ownership lookup, helper call, flash + redirect)
- `database/queries.py` — add `delete_expense(expense_id, user_id)` helper
- `templates/profile.html` — add the Delete button/form to the Actions cell
- `static/css/profile.css` — style the Delete button (danger variant, CSS variables only)
- `static/js/main.js` — add the confirm-on-submit handler for `form[data-confirm]`

## Files to create

None.

## New dependencies

No new dependencies.

## Rules for implementation

- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — the delete statement must be `DELETE FROM expenses WHERE id = ? AND user_id = ?`
- Passwords hashed with werkzeug (unchanged, but this project rule always applies)
- Use CSS variables from `static/css/style.css` for all colors — never hardcode hex values
- All templates extend `base.html`
- DB logic lives in `database/queries.py` — never inline SQL in `app.py`
- Delete helper returns the cursor `rowcount` so the route can distinguish "not found / not owned" from "deleted"
- Route must check `session.get("user_id")` first and redirect to `url_for("login")` when unauthenticated — same pattern as `edit_expense`
- CSRF token must be validated with `hmac.compare_digest` exactly as in `add_expense`/`edit_expense`; on mismatch `abort(400, description="Invalid form submission. Refresh and try again.")`
- If the expense does not exist or belongs to another user → `abort(404)`
- After a successful delete, `flash("Expense deleted successfully.", "success")` and redirect to `url_for("profile")` — never re-render anything
- Templates use `url_for()` for the form action — no hardcoded URLs
- The confirm handler must be vanilla JS in `static/js/main.js` — no inline `onclick`, no JS frameworks
- Do not touch the other stub routes or the `analytics` route

## Tests to write

New file: `tests/test_delete_expense.py`, mirroring the fixture/helpers style of `tests/test_edit_expense.py`.

| Area | Test |
|---|---|
| Helper | `delete_expense` removes an owned expense; second call (or foreign `user_id`) leaves rowcount 0 |
| Helper | Deleting via a different `user_id` leaves the expense intact |
| Route | GET to `/expenses/<id>/delete` returns 405 |
| Route | Unauthenticated POST redirects to login |
| Route | POST with missing/invalid CSRF token returns 400 |
| Route | POST for a non-existent or other user's expense returns 404 |
| Route | POST for own expense deletes it → row gone from DB, redirect to `/profile`, page flashes success |
| Template | Profile Actions cell contains the Delete form with CSRF token and confirm attribute |

## Definition of done

- [ ] `pytest` passes with the new `tests/test_delete_expense.py` included, no existing tests broken
- [ ] Visiting `/expenses/<id>/delete` with GET returns 405 (no string stub response)
- [ ] POSTing to `/expenses/<id>/delete` while logged out redirects to `/login`
- [ ] POSTing without/with an invalid CSRF token returns 400
- [ ] POSTing for a non-existent or another user's expense returns 404
- [ ] POSTing for one's own expense deletes the row from the database and redirects to the profile
- [ ] The profile page shows an "Expense deleted successfully." flash after deletion
- [ ] Deleting removes the transaction from the summary stats, recent transactions, and category breakdown on the next profile load
- [ ] Each profile transaction row shows a Delete button styled with CSS variables (danger look), guarded by a confirmation dialog
- [ ] App still runs on port 5001; `init_db()`/`seed_db()` behavior unchanged
