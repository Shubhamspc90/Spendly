# Spec: Add Expance

## Overview
The **Add Expense** feature enhances the Spendly dashboard by allowing logged‑in users to record new expenses.  It adds a second page to the user‑experience flow: the user can visit `/expenses/add`, fill out a form, and have the data stored in the existing `expenses` table.  This completes the CRUD cycle for expense records, making the tracker fully functional.

## Depends on
- 02 Registration
- 03 Login and Logout
- 04 Profile Page
- 05 Backend routes for profile page
- 06 Date filter for profile page

## Routes
| Method | Path | Description | Access |
|---|---|---|---|
| GET | `/expenses/add` | Render a form to add a new expense. | logged‑in |
| POST | `/expenses/add` | Validate and insert an expense, then redirect to profile. | logged‑in |

## Database changes
No new tables or columns are required for this step.  The existing `expenses` table has the columns:
```
id, user_id, amount, category, date, description, created_at
```
All required fields are already present.

## Templates
**Create**:
- `templates/add_expense.html`
- `static/css/add_expense.css` – page-specific styles for the form.

**Modify**:
- `templates/base.html`
- `templates/login.html`
- `static/css/style.css`

## Files to change
- `app.py`
- `database/db.py`
- `templates/base.html`
- `templates/login.html`
- `static/css/style.css`

## Files to create
- `templates/add_expense.html`
- `static/css/add_expense.css`
- `tests/test_add_expense.py`

## New dependencies
No new dependencies.

## Rules for implementation
- Keep the Flask‑only stack; no framework changes.
- All SQL must remain parameterised, using `?` placeholders.
- Validate positive amounts, supported categories, ISO dates, and CSRF tokens on the server.
- The `amount` field is stored as a `REAL`; `date` is stored as `TEXT` in `YYYY-MM-DD` format.
- The form uses `url_for("add_expense")` for the action attribute.
- Styling must use CSS custom properties (e.g., `--color-primary`) instead of hard‑coded hex values.
- Every template must extend `base.html` and define a `content` block.
- Use Flask’s `session` logic for simple CSRF protection; no new packages.

## Definition of Done
1. The server starts with `python app.py` and a clean `spendly.db`.
2. An authenticated user visits `http://localhost:5001/expenses/add` and sees a form.
3. Valid submissions are stored and redirect to the profile; invalid submissions return clear form errors without inserting data.
4. The `templates/add_expense.html` file is present, extend `base.html`, and contains the form.
5. The spec file `.claude/specs/07-add-expance.md` is saved.
6. POST requests require a valid session CSRF token.
7. Amount, category, date, and description are validated server-side.
