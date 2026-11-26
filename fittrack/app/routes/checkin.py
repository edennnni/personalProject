import secrets
from datetime import timedelta

import segno
from flask import Blueprint, current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from ..auth import admin_required, login_required
from ..db import execute, get_db, query
from ..utils import ApiError, json_body, utcnow

bp = Blueprint("checkin", __name__, url_prefix="/api/checkin")

TOKEN_SALT = "gym-checkin"


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=TOKEN_SALT)


def make_token():
    return _serializer().dumps({"gym": "main", "n": secrets.token_hex(4)})


def verify_token(token):
    try:
        _serializer().loads(token, max_age=current_app.config["CHECKIN_TOKEN_TTL"])
    except SignatureExpired:
        raise ApiError("That QR code has expired. Scan the screen at the front desk again.", 410)
    except BadSignature:
        raise ApiError("That doesn't look like a FitTrack gym QR code.", 400)


def close_stale_sessions(user_id):
    """Sessions left open for too long (forgot to clock out) are closed automatically."""
    cutoff = utcnow() - timedelta(hours=current_app.config["STALE_SESSION_HOURS"])
    execute(
        "UPDATE checkins SET checked_out_at = checked_in_at + INTERVAL 90 MINUTE, auto_closed = 1 "
        "WHERE user_id = %s AND checked_out_at IS NULL AND checked_in_at < %s",
        (user_id, cutoff),
    )


def open_session(user_id):
    close_stale_sessions(user_id)
    return query(
        "SELECT id, checked_in_at FROM checkins WHERE user_id = %s AND checked_out_at IS NULL "
        "ORDER BY checked_in_at DESC LIMIT 1",
        (user_id,),
        one=True,
    )


def _minutes_since(moment):
    return max(0, int((utcnow() - moment).total_seconds() // 60))


def status_for(user_id):
    active = open_session(user_id)
    month_start = utcnow().replace(day=1, hour=0, minute=0, second=0)
    stats = query(
        "SELECT COUNT(*) AS visits, COALESCE(SUM(TIMESTAMPDIFF(MINUTE, checked_in_at, "
        "COALESCE(checked_out_at, UTC_TIMESTAMP()))), 0) AS minutes "
        "FROM checkins WHERE user_id = %s AND checked_in_at >= %s",
        (user_id, month_start),
        one=True,
    )
    avg = query(
        "SELECT COALESCE(AVG(TIMESTAMPDIFF(MINUTE, checked_in_at, checked_out_at)), 0) AS avg_min "
        "FROM checkins WHERE user_id = %s AND checked_out_at IS NOT NULL AND checked_in_at >= %s",
        (user_id, utcnow() - timedelta(days=30)),
        one=True,
    )
    return {
        "active": (
            {"id": active["id"], "checked_in_at": active["checked_in_at"], "minutes": _minutes_since(active["checked_in_at"])}
            if active
            else None
        ),
        "month_visits": int(stats["visits"]),
        "month_minutes": int(stats["minutes"]),
        "avg_minutes": round(float(avg["avg_min"])),
    }


@bp.get("/status")
@login_required
def status():
    return jsonify(status_for(g.user["id"]))


@bp.get("/history")
@login_required
def history():
    limit = min(max(int(request.args.get("limit", 20) or 20), 1), 100)
    rows = query(
        "SELECT id, checked_in_at, checked_out_at, auto_closed, "
        "TIMESTAMPDIFF(MINUTE, checked_in_at, COALESCE(checked_out_at, UTC_TIMESTAMP())) AS minutes "
        "FROM checkins WHERE user_id = %s ORDER BY checked_in_at DESC LIMIT %s",
        (g.user["id"], limit),
    )
    return jsonify(sessions=rows)


@bp.post("/scan")
@login_required
def scan():
    """Validate a kiosk QR token and toggle the member between clocked-in and clocked-out."""
    token = json_body().get("token")
    if not isinstance(token, str) or not token:
        raise ApiError("No QR code was provided.")
    verify_token(token.strip())

    uid = g.user["id"]
    conn = get_db()
    gap = current_app.config["CHECKIN_MIN_GAP_SECONDS"]
    conn.begin()
    try:
        # Serialise concurrent scans from the same member.
        query("SELECT id FROM users WHERE id = %s FOR UPDATE", (uid,))
        current = open_session(uid)
        now = utcnow()
        last = query(
            "SELECT GREATEST(checked_in_at, COALESCE(checked_out_at, checked_in_at)) AS last_event "
            "FROM checkins WHERE user_id = %s ORDER BY id DESC LIMIT 1",
            (uid,),
            one=True,
        )
        if last and (now - last["last_event"]).total_seconds() < gap:
            raise ApiError("You just scanned. Wait a few seconds before scanning again.", 429)

        if current:
            execute("UPDATE checkins SET checked_out_at = %s WHERE id = %s", (now, current["id"]))
            result = {"action": "clock_out", "minutes": _minutes_since(current["checked_in_at"]), "at": now}
        else:
            execute("INSERT INTO checkins (user_id, checked_in_at) VALUES (%s, %s)", (uid, now))
            result = {"action": "clock_in", "minutes": 0, "at": now}
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return jsonify(result=result, status=status_for(uid))


@bp.get("/kiosk")
@admin_required
def kiosk():
    """Fresh signed QR for the front-desk screen, plus who is inside right now."""
    token = make_token()
    url = f"{request.host_url}scan?t={token}"
    svg = segno.make(url, error="m").svg_inline(scale=8, border=2, dark="#0a0b0d", light="#ffffff", omitsize=True)
    cutoff = utcnow() - timedelta(hours=current_app.config["STALE_SESSION_HOURS"])
    inside = query(
        "SELECT u.name, c.checked_in_at FROM checkins c JOIN users u ON u.id = c.user_id "
        "WHERE c.checked_out_at IS NULL AND c.checked_in_at >= %s ORDER BY c.checked_in_at",
        (cutoff,),
    )
    today_start = utcnow().replace(hour=0, minute=0, second=0)
    visits_today = query("SELECT COUNT(*) AS c FROM checkins WHERE checked_in_at >= %s", (today_start,), one=True)["c"]
    return jsonify(
        token=token,
        url=url,
        svg=svg,
        ttl=current_app.config["CHECKIN_TOKEN_TTL"],
        inside=inside,
        visits_today=visits_today,
    )
