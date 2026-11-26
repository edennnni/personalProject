import hmac
import secrets
from functools import wraps

from flask import g, jsonify, redirect, request, session, url_for

from .db import query

PUBLIC_USER_FIELDS = (
    "id", "name", "email", "role", "height_cm", "goal_weight_kg", "calorie_goal",
    "protein_goal", "carbs_goal", "fat_goal", "weekly_workout_goal",
)


def public_user(user):
    return {k: user[k] for k in PUBLIC_USER_FIELDS} if user else None


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def load_user():
    g.user = None
    uid = session.get("uid")
    if uid:
        g.user = query("SELECT * FROM users WHERE id = %s", (uid,), one=True)
        if g.user is None:
            session.clear()


def check_csrf():
    """Reject state-changing API calls that lack the session's CSRF token."""
    if request.method in ("GET", "HEAD", "OPTIONS") or not request.path.startswith("/api/"):
        return None
    sent = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf", "")
    if not expected or not hmac.compare_digest(sent, expected):
        return jsonify(error="Security token missing or expired. Refresh the page and try again."), 403
    return None


def login_user(user):
    session.clear()
    session.permanent = True
    session["uid"] = user["id"]
    csrf_token()


def _deny(status, message):
    if request.path.startswith("/api/"):
        return jsonify(error=message), status
    if status == 401:
        return redirect(url_for("pages.login", next=request.full_path.rstrip("?")))
    return redirect(url_for("pages.dashboard"))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return _deny(401, "Please sign in to continue.")
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return _deny(401, "Please sign in to continue.")
        if g.user["role"] != "admin":
            return _deny(403, "Staff access required.")
        return view(*args, **kwargs)

    return wrapped
