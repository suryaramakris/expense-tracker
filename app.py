import logging
import os
import re
import secrets
import sqlite3
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import wraps

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import (
    create_user,
    get_category_totals,
    get_db,
    get_recent_expenses,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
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


CATEGORY_CLASSES = {
    "Food": "cat-food",
    "Transport": "cat-transport",
    "Bills": "cat-bills",
    "Health": "cat-health",
    "Entertainment": "cat-entertainment",
    "Shopping": "cat-shopping",
    "Other": "cat-other",
}


def percent_share(part, whole):
    """Return part as a percentage of whole, rounded half-up to one decimal."""
    if not whole:
        return 0.0
    share = Decimal(str(part)) / Decimal(str(whole)) * 100
    return float(share.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def summarize_categories(rows):
    """Summarise get_category_totals() output for the profile page.
    Pure function, no DB access. Each category's offset is the sum of the
    totals before it, which positions its segment in the spending bar."""
    total = round(sum(r["total"] for r in rows), 2)
    categories = []
    offset = 0
    for r in sorted(rows, key=lambda r: (-r["total"], r["category"])):
        categories.append({
            "category": r["category"],
            "total": r["total"],
            "total_display": format_currency(r["total"]),
            "count": r["count"],
            "share": percent_share(r["total"], total),
            "offset": offset,
            "css_class": CATEGORY_CLASSES.get(r["category"], "cat-other"),
        })
        offset = round(offset + r["total"], 2)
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

    summary = summarize_categories(get_category_totals(user["id"]))
    recent = get_recent_expenses(user["id"], limit=10)

    return render_template(
        "profile.html",
        user=user,
        initial=user["name"][:1].upper(),
        member_since=format_member_since(user["created_at"]),
        summary=summary,
        recent=[
            {
                "date": format_date(row["date"]),
                "category": row["category"],
                "description": row["description"] or "—",
                "amount": format_currency(row["amount"]),
            }
            for row in recent
        ],
    )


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
    app.run(debug=True, port=5001)
