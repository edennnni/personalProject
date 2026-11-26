from flask import Blueprint, g, jsonify, request

from ..auth import login_required
from ..db import execute, query
from ..utils import ApiError, clean_date, clean_number, clean_text, json_body

bp = Blueprint("records", __name__, url_prefix="/api/records")


def estimate_1rm(weight, reps):
    """Epley formula; a single rep is its own 1RM."""
    return round(weight if reps == 1 else weight * (1 + reps / 30), 2)


def recompute_pr_flags(user_id, exercise_id):
    """A lift is a PR when its estimated 1RM beats everything logged before it."""
    lifts = query(
        "SELECT id, est_1rm, is_pr FROM lifts WHERE user_id = %s AND exercise_id = %s ORDER BY achieved_on, id",
        (user_id, exercise_id),
    )
    best = 0.0
    for lift in lifts:
        is_pr = 1 if float(lift["est_1rm"]) > best else 0
        best = max(best, float(lift["est_1rm"]))
        if is_pr != lift["is_pr"]:
            execute("UPDATE lifts SET is_pr = %s WHERE id = %s", (is_pr, lift["id"]))


@bp.get("")
@login_required
def personal_records():
    rows = query(
        "SELECT * FROM ("
        "  SELECT l.id, l.exercise_id, e.name AS exercise, e.muscle_group, l.weight_kg, l.reps, l.est_1rm, l.achieved_on,"
        "    ROW_NUMBER() OVER (PARTITION BY l.exercise_id ORDER BY l.est_1rm DESC, l.achieved_on DESC, l.id DESC) AS rn,"
        "    COUNT(*) OVER (PARTITION BY l.exercise_id) AS total_lifts"
        "  FROM lifts l JOIN exercises e ON e.id = l.exercise_id WHERE l.user_id = %s"
        ") ranked WHERE rn = 1 ORDER BY est_1rm DESC",
        (g.user["id"],),
    )
    for r in rows:
        r.pop("rn", None)
    summary = query(
        "SELECT COUNT(*) AS total, COALESCE(SUM(is_pr), 0) AS prs, COALESCE(SUM(weight_kg * reps), 0) AS volume "
        "FROM lifts WHERE user_id = %s",
        (g.user["id"],),
        one=True,
    )
    return jsonify(records=rows, summary={k: float(v) for k, v in summary.items()})


@bp.get("/progress")
@login_required
def progress():
    try:
        exercise_id = int(request.args.get("exercise_id", ""))
    except ValueError:
        raise ApiError("exercise_id is required.")
    rows = query(
        "SELECT achieved_on, MAX(est_1rm) AS est_1rm, MAX(weight_kg) AS weight_kg FROM lifts "
        "WHERE user_id = %s AND exercise_id = %s GROUP BY achieved_on ORDER BY achieved_on",
        (g.user["id"], exercise_id),
    )
    return jsonify(
        labels=[r["achieved_on"] for r in rows],
        est_1rm=[r["est_1rm"] for r in rows],
        weight=[r["weight_kg"] for r in rows],
    )


@bp.get("/log")
@login_required
def log():
    limit = min(max(int(request.args.get("limit", 30) or 30), 1), 200)
    rows = query(
        "SELECT l.id, l.exercise_id, e.name AS exercise, l.weight_kg, l.reps, l.est_1rm, l.achieved_on, l.is_pr, l.notes "
        "FROM lifts l JOIN exercises e ON e.id = l.exercise_id WHERE l.user_id = %s "
        "ORDER BY l.achieved_on DESC, l.id DESC LIMIT %s",
        (g.user["id"], limit),
    )
    return jsonify(lifts=rows)


@bp.post("")
@login_required
def log_lift():
    data = json_body()
    exercise_id = clean_number(data, "exercise_id", 1, 10**9, "Exercise", integer=True)
    if not query("SELECT id FROM exercises WHERE id = %s", (exercise_id,), one=True):
        raise ApiError("Exercise not found.", 404)
    weight = clean_number(data, "weight_kg", 0, 1500, "Weight")
    reps = clean_number(data, "reps", 1, 100, "Reps", integer=True)
    day = clean_date(data, "achieved_on")
    notes = clean_text(data, "notes", "Notes", 300, required=False)

    uid = g.user["id"]
    previous_best = query(
        "SELECT COALESCE(MAX(est_1rm), 0) AS best FROM lifts WHERE user_id = %s AND exercise_id = %s",
        (uid, exercise_id),
        one=True,
    )["best"]
    est = estimate_1rm(weight, reps)
    lift_id = execute(
        "INSERT INTO lifts (user_id, exercise_id, weight_kg, reps, est_1rm, achieved_on, notes) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (uid, exercise_id, weight, reps, est, day, notes),
    )
    recompute_pr_flags(uid, exercise_id)
    is_pr = bool(query("SELECT is_pr FROM lifts WHERE id = %s", (lift_id,), one=True)["is_pr"])
    return (
        jsonify(
            id=lift_id,
            est_1rm=est,
            is_pr=is_pr,
            improvement=round(est - float(previous_best), 2) if is_pr and previous_best else None,
        ),
        201,
    )


@bp.delete("/<int:lift_id>")
@login_required
def delete_lift(lift_id):
    row = query("SELECT exercise_id FROM lifts WHERE id = %s AND user_id = %s", (lift_id, g.user["id"]), one=True)
    if not row:
        raise ApiError("Lift not found.", 404)
    execute("DELETE FROM lifts WHERE id = %s", (lift_id,))
    recompute_pr_flags(g.user["id"], row["exercise_id"])
    return jsonify(ok=True)
