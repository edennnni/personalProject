import re
import time

import pymysql
from flask import Blueprint, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth import csrf_token, login_required, login_user, public_user
from ..db import execute, query
from ..utils import ApiError, clean_number, clean_text, json_body

bp = Blueprint("auth_api", __name__, url_prefix="/api/auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_failed_logins = {}
MAX_FAILURES = 8
WINDOW_SECONDS = 300


def _throttle_key(email):
    return f"{request.remote_addr}:{email}"


def _is_throttled(key):
    now = time.time()
    recent = [t for t in _failed_logins.get(key, []) if now - t < WINDOW_SECONDS]
    _failed_logins[key] = recent
    return len(recent) >= MAX_FAILURES


@bp.post("/register")
def register():
    data = json_body()
    name = clean_text(data, "name", "Name", 100)
    email = clean_text(data, "email", "Email", 190).lower()
    password = data.get("password")
    if not EMAIL_RE.match(email):
        raise ApiError("Enter a valid email address.")
    if not isinstance(password, str) or not 8 <= len(password) <= 72:
        raise ApiError("Password must be between 8 and 72 characters.")
    try:
        uid = execute(
            "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
            (name, email, generate_password_hash(password)),
        )
    except pymysql.err.IntegrityError:
        raise ApiError("An account with that email already exists.", 409)
    user = query("SELECT * FROM users WHERE id = %s", (uid,), one=True)
    login_user(user)
    return jsonify(user=public_user(user), csrf=csrf_token()), 201


@bp.post("/login")
def login():
    data = json_body()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password")
    key = _throttle_key(email)
    if _is_throttled(key):
        raise ApiError("Too many failed attempts. Try again in a few minutes.", 429)
    user = query("SELECT * FROM users WHERE email = %s", (email,), one=True)
    if not user or not isinstance(password, str) or not check_password_hash(user["password_hash"], password):
        _failed_logins.setdefault(key, []).append(time.time())
        raise ApiError("Invalid email or password.", 401)
    _failed_logins.pop(key, None)
    login_user(user)
    return jsonify(user=public_user(user), csrf=csrf_token())


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@bp.get("/me")
@login_required
def me():
    return jsonify(user=public_user(g.user))


@bp.patch("/profile")
@login_required
def update_profile():
    data = json_body()
    fields = {
        "name": clean_text(data, "name", "Name", 100),
        "height_cm": clean_number(data, "height_cm", 100, 250, "Height", required=False),
        "goal_weight_kg": clean_number(data, "goal_weight_kg", 30, 300, "Goal weight", required=False),
        "calorie_goal": clean_number(data, "calorie_goal", 800, 8000, "Calorie goal", integer=True),
        "protein_goal": clean_number(data, "protein_goal", 0, 600, "Protein goal", integer=True),
        "carbs_goal": clean_number(data, "carbs_goal", 0, 1000, "Carbs goal", integer=True),
        "fat_goal": clean_number(data, "fat_goal", 0, 400, "Fat goal", integer=True),
        "weekly_workout_goal": clean_number(data, "weekly_workout_goal", 1, 14, "Weekly workout goal", integer=True),
    }
    assignments = ", ".join(f"{col} = %s" for col in fields)
    execute(f"UPDATE users SET {assignments} WHERE id = %s", (*fields.values(), g.user["id"]))
    user = query("SELECT * FROM users WHERE id = %s", (g.user["id"],), one=True)
    return jsonify(user=public_user(user))


@bp.post("/password")
@login_required
def change_password():
    data = json_body()
    current = data.get("current_password")
    new = data.get("new_password")
    if not isinstance(current, str) or not check_password_hash(g.user["password_hash"], current):
        raise ApiError("Current password is incorrect.", 403)
    if not isinstance(new, str) or not 8 <= len(new) <= 72:
        raise ApiError("New password must be between 8 and 72 characters.")
    execute("UPDATE users SET password_hash = %s WHERE id = %s", (generate_password_hash(new), g.user["id"]))
    return jsonify(ok=True)
