import calendar
import logging
import os
import re
import secrets
import sqlite3
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import wraps

from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import (
    create_expense,
    create_user,
    get_category_totals,
    get_db,
    get_expense_for_user,
    get_recent_expenses,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
    update_expense,
)

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
if not os.environ.get("SECRET_KEY"):
    logging.getLogger(__name__).warning(
        "SECRET_KEY is not set; using a random key. Sessions will not survive a restart."
    )
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Used when the email is unknown, so login takes the same time either way.
DUMMY_HASH = generate_password_hash("unused-dummy-password", method="pbkdf2:sha256")

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Validation                                                          #
# ------------------------------------------------------------------ #

EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
DUPLICATE_EMAIL_MSG = "An account with this email already exists."


def validate_registration(name, email, password):
    """Return the first validation error message, or None if all checks pass.
    Expects name and email already trimmed; email already lowercased."""
    if not name:
        return "Full name is required."
    if len(name) > 100:
        return "Full name must be 100 characters or fewer."
    if not email:
        return "Email address is required."
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        return "Please enter a valid email address."
    if not password:
        return "Password is required."
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if len(password) > 128:
        return "Password must be 128 characters or fewer."
    return None


CATEGORIES = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]
AMOUNT_MAX = Decimal("1000000.00")
AMOUNT_RE = re.compile(r"-?[0-9]{1,12}(\.[0-9]{1,2})?")
DESCRIPTION_MAX = 200


def validate_expense(amount, category, date_value, description):
    """Return (amount_decimal, error). On success error is None and amount is
    a Decimal with at most two places. Expects trimmed inputs."""
    if not amount:
        return None, "Amount is required."
    if not AMOUNT_RE.fullmatch(amount):
        return None, "Please enter a valid amount."
    value = Decimal(amount)
    if value <= 0:
        return None, "Amount must be greater than zero."
    if value > AMOUNT_MAX:
        return None, "Amount must be ₹10,00,000.00 or less."
    if category not in CATEGORIES:
        return None, "Please choose a category from the list."
    if not date_value:
        return None, "Date is required."
    parsed = parse_iso_date(date_value)
    if parsed is None:
        return None, "Please enter a valid date."
    if parsed > date.today():
        return None, "Date cannot be in the future."
    if len(description) > DESCRIPTION_MAX:
        return None, "Description must be 200 characters or fewer."
    return value, None


# ------------------------------------------------------------------ #
# Profile helpers                                                     #
# ------------------------------------------------------------------ #

def format_currency(amount):
    """Format as rupees with Indian grouping and two decimals.
    Example: 1234567.891 -> '₹12,34,567.89'. Rounds half-up."""
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if value < 0 else ""
    integer, fraction = f"{abs(value):.2f}".split(".")
    if len(integer) > 3:
        head, tail = integer[:-3], integer[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        integer = ",".join(groups + [tail])
    return f"{sign}₹{integer}.{fraction}"


def format_date(value):
    """'2026-03-05' -> '05 Mar 2026'. Returns the raw value if it does not parse."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y")
    except (ValueError, TypeError):
        return value


def format_member_since(created_at):
    """'2026-12-29 17:39:00' -> 'December 2026'. Returns '—' if it does not parse."""
    try:
        return datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S").strftime("%B %Y")
    except (ValueError, TypeError):
        return "—"


DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def parse_iso_date(value):
    """'2026-03-05' -> date(2026, 3, 5). Returns None unless it is a real
    date in exactly YYYY-MM-DD form."""
    if not DATE_RE.fullmatch(value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def month_range(today, months):
    """Return (first day, last day) of the `months` calendar months ending
    with today's month."""
    year, month0 = divmod(today.year * 12 + today.month - months, 12)
    last_day = calendar.monthrange(today.year, today.month)[1]
    return date(year, month0 + 1, 1), today.replace(day=last_day)


def resolve_period(args, today):
    """Turn /profile query parameters into the period to show.
    Pure function: `args` is any mapping with .get(), `today` is a date.
    start and end are 'YYYY-MM-DD' strings, or None for all time."""
    period = {"key": "all", "start": None, "end": None, "label": "All time",
              "error": None, "custom_open": False, "from_value": "", "to_value": ""}
    key = args.get("range", "")

    if key == "this-month":
        start, end = month_range(today, 1)
    elif key == "last-3-months":
        start, end = month_range(today, 3)
    elif key == "custom":
        from_value = args.get("from", "").strip()
        to_value = args.get("to", "").strip()
        period.update(custom_open=True, from_value=from_value, to_value=to_value)
        if not from_value or not to_value:
            period["error"] = "Please choose both a start and an end date."
            return period
        start, end = parse_iso_date(from_value), parse_iso_date(to_value)
        if start is None or end is None:
            period["error"] = "Please enter valid dates."
            return period
        if start > end:
            period["error"] = "Start date must be on or before the end date."
            return period
    else:
        return period

    start, end = start.isoformat(), end.isoformat()
    label = format_date(start)
    if start != end:
        label += " – " + format_date(end)
    period.update(key=key, start=start, end=end, label=label)
    return period


def percent_share(part, whole):
    """Return part as a percentage of whole, rounded half-up to one decimal."""
    if not whole:
        return 0.0
    share = Decimal(str(part)) / Decimal(str(whole)) * 100
    return float(share.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def summarize_categories(rows):
    """Summarise get_category_totals() output for the profile page.
    Pure function, no DB access."""
    total = round(sum(r["total"] for r in rows), 2)
    categories = []
    for r in sorted(rows, key=lambda r: (-r["total"], r["category"])):
        categories.append({
            "category": r["category"],
            "total": r["total"],
            "total_display": format_currency(r["total"]),
            "count": r["count"],
            "share": percent_share(r["total"], total),
        })
    top = categories[0]["category"] if categories else None
    return {
        "total": total,
        "total_display": format_currency(total),
        "count": sum(r["count"] for r in rows),
        "top_category": top,
        "top_display": top or "—",
        "categories": categories,
    }


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("landing"))

    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    error = validate_registration(name, email, password)
    if error:
        return render_template("register.html", error=error, name=name, email=email), 400

    if get_user_by_email(email):
        return render_template("register.html", error=DUPLICATE_EMAIL_MSG,
                               name=name, email=email), 409

    try:
        create_user(name, email, generate_password_hash(password, method="pbkdf2:sha256"))
    except sqlite3.IntegrityError:
        # Another request registered this email between the check and the insert.
        return render_template("register.html", error=DUPLICATE_EMAIL_MSG,
                               name=name, email=email), 409

    return redirect(url_for("login"))


def login_required(view):
    """Redirect visitors with no signed-in user to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if "user_id" in session:
            return redirect(url_for("profile"))
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        return render_template("login.html", error="Please enter your email and password.",
                               email=email), 400

    user = get_user_by_email(email)
    password_ok = check_password_hash(user["password_hash"] if user else DUMMY_HASH, password)
    if not user or not password_ok:
        return render_template("login.html", error="Invalid email or password.",
                               email=email), 401

    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/terms-and-conditions")
def terms_conditions():
    return render_template("terms_conditions.html")


@app.route("/privacy-policy")
def privacy_policy():
    return render_template("privacy_policy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/profile")
@login_required
def profile():
    user = get_user_by_id(session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    period = resolve_period(request.args, date.today())
    summary = summarize_categories(
        get_category_totals(user["id"], start=period["start"], end=period["end"]))
    recent = get_recent_expenses(user["id"], limit=10,
                                 start=period["start"], end=period["end"])

    body = render_template(
        "profile.html",
        user=user,
        initial=user["name"][:1].upper(),
        member_since=format_member_since(user["created_at"]),
        summary=summary,
        period=period,
        recent=[
            {
                "id": row["id"],
                "date": format_date(row["date"]),
                "category": row["category"],
                "description": row["description"] or "—",
                "amount": format_currency(row["amount"]),
            }
            for row in recent
        ],
    )
    return body, 400 if period["error"] else 200


@app.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    user = get_user_by_id(session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template("add_expense.html", today=date.today().isoformat(),
                               categories=CATEGORIES,
                               form={"amount": "", "category": "",
                                     "date": date.today().isoformat(), "description": ""})

    form = {
        "amount": request.form.get("amount", "").strip(),
        "category": request.form.get("category", "").strip(),
        "date": request.form.get("date", "").strip(),
        "description": request.form.get("description", "").strip(),
    }
    value, error = validate_expense(form["amount"], form["category"],
                                    form["date"], form["description"])
    if error:
        return render_template("add_expense.html", today=date.today().isoformat(),
                               categories=CATEGORIES, form=form, error=error), 400

    create_expense(user["id"], float(value), form["category"], form["date"],
                   form["description"] or None)
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(id):
    user = get_user_by_id(session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    expense = get_expense_for_user(user["id"], id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            expense_id=id,
            today=date.today().isoformat(),
            categories=CATEGORIES,
            form={
                "amount": f"{expense['amount']:.2f}",
                "category": expense["category"],
                "date": expense["date"],
                "description": expense["description"] or "",
            },
        )

    form = {
        "amount": request.form.get("amount", "").strip(),
        "category": request.form.get("category", "").strip(),
        "date": request.form.get("date", "").strip(),
        "description": request.form.get("description", "").strip(),
    }
    value, error = validate_expense(
        form["amount"], form["category"], form["date"], form["description"]
    )
    if error:
        return (
            render_template(
                "edit_expense.html",
                expense_id=id,
                today=date.today().isoformat(),
                categories=CATEGORIES,
                form=form,
                error=error,
            ),
            400,
        )

    if not update_expense(
        user["id"],
        id,
        float(value),
        form["category"],
        form["date"],
        form["description"] or None,
    ):
        abort(404)
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
