from datetime import date, timedelta

from flask import Blueprint, g, jsonify

from ..auth import login_required
from ..db import execute, query
from ..utils import ApiError, clean_choice, clean_date, clean_number, clean_text, json_body, week_start
from .checkin import status_for

bp = Blueprint("dashboard", __name__, url_prefix="/api")

WORKOUT_TYPES = ["Strength", "Cardio", "HIIT", "Mobility", "Sport", "Other"]


def _streak(active_days, today):
    """Consecutive days with any activity, allowing today to still be pending."""
    day = today if today in active_days else today - timedelta(days=1)
    count = 0
    while day in active_days:
        count += 1
        day -= timedelta(days=1)
    return count


@bp.get("/dashboard")
@login_required
def dashboard():
    user = g.user
    uid = user["id"]
    today = date.today()
    this_week = week_start(today)
    first_week = this_week - timedelta(weeks=7)
    month_start = today.replace(day=1)

    week_workouts = query(
        "SELECT COUNT(*) AS c, COALESCE(SUM(duration_min), 0) AS minutes FROM workouts "
        "WHERE user_id = %s AND performed_on >= %s",
        (uid, this_week),
        one=True,
    )

    # Weekly training volume (kg lifted) for the last 8 weeks
    weeks = [first_week + timedelta(weeks=i) for i in range(8)]
    volume = {w: 0.0 for w in weeks}
    for row in query(
        "SELECT achieved_on AS d, SUM(weight_kg * reps) AS v FROM lifts "
        "WHERE user_id = %s AND achieved_on >= %s GROUP BY achieved_on",
        (uid, first_week),
    ):
        volume[week_start(row["d"])] = volume.get(week_start(row["d"]), 0.0) + float(row["v"])

    # Gym attendance per week
    visits = {w: 0 for w in weeks}
    minutes = {w: 0 for w in weeks}
    for row in query(
        "SELECT checked_in_at, TIMESTAMPDIFF(MINUTE, checked_in_at, COALESCE(checked_out_at, UTC_TIMESTAMP())) AS m "
        "FROM checkins WHERE user_id = %s AND checked_in_at >= %s",
        (uid, first_week),
    ):
        wk = week_start(row["checked_in_at"].date())
        if wk in visits:
            visits[wk] += 1
            minutes[wk] += int(row["m"])

    # Body weight (90 days)
    weights = query(
        "SELECT logged_on, weight_kg FROM body_weights WHERE user_id = %s AND logged_on >= %s ORDER BY logged_on",
        (uid, today - timedelta(days=90)),
    )
    latest_weight = query(
        "SELECT weight_kg, logged_on FROM body_weights WHERE user_id = %s ORDER BY logged_on DESC LIMIT 1",
        (uid,),
        one=True,
    )

    # Calories for the last 7 days + today's macros
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    cals = {d: 0 for d in days}
    for row in query(
        "SELECT logged_on, SUM(calories) AS c FROM meals WHERE user_id = %s AND logged_on >= %s GROUP BY logged_on",
        (uid, days[0]),
    ):
        cals[row["logged_on"]] = int(row["c"])
    macros = query(
        "SELECT COALESCE(SUM(calories),0) AS calories, COALESCE(SUM(protein),0) AS protein, "
        "COALESCE(SUM(carbs),0) AS carbs, COALESCE(SUM(fat),0) AS fat FROM meals WHERE user_id = %s AND logged_on = %s",
        (uid, today),
        one=True,
    )

    # Streak across workouts, lifts and gym visits
    active = set()
    since = today - timedelta(days=120)
    for sql in (
        "SELECT DISTINCT performed_on AS d FROM workouts WHERE user_id = %s AND performed_on >= %s",
        "SELECT DISTINCT achieved_on AS d FROM lifts WHERE user_id = %s AND achieved_on >= %s",
        "SELECT DISTINCT DATE(checked_in_at) AS d FROM checkins WHERE user_id = %s AND DATE(checked_in_at) >= %s",
    ):
        active.update(r["d"] for r in query(sql, (uid, since)))

    recent_prs = query(
        "SELECT l.id, e.name AS exercise, l.weight_kg, l.reps, l.est_1rm, l.achieved_on FROM lifts l "
        "JOIN exercises e ON e.id = l.exercise_id WHERE l.user_id = %s AND l.is_pr = 1 "
        "ORDER BY l.achieved_on DESC, l.id DESC LIMIT 5",
        (uid,),
    )
    recent_workouts = query(
        "SELECT id, name, workout_type, performed_on, duration_min, calories_burned FROM workouts "
        "WHERE user_id = %s ORDER BY performed_on DESC, id DESC LIMIT 5",
        (uid,),
    )
    prs_this_month = query(
        "SELECT COUNT(*) AS c FROM lifts WHERE user_id = %s AND is_pr = 1 AND achieved_on >= %s",
        (uid, month_start),
        one=True,
    )["c"]

    checkin = status_for(uid)
    return jsonify(
        stats={
            "workouts_this_week": week_workouts["c"],
            "workout_goal": user["weekly_workout_goal"],
            "minutes_this_week": int(week_workouts["minutes"]),
            "streak": _streak(active, today),
            "volume_this_week": round(volume.get(this_week, 0)),
            "prs_this_month": prs_this_month,
            "gym_visits_month": checkin["month_visits"],
            "calories_today": int(macros["calories"]),
            "calorie_goal": user["calorie_goal"],
            "current_weight": latest_weight["weight_kg"] if latest_weight else None,
            "goal_weight": user["goal_weight_kg"],
        },
        volume={"labels": [w.isoformat() for w in weeks], "values": [round(volume[w]) for w in weeks]},
        attendance={
            "labels": [w.isoformat() for w in weeks],
            "visits": [visits[w] for w in weeks],
            "minutes": [minutes[w] for w in weeks],
        },
        weight={"labels": [r["logged_on"] for r in weights], "values": [r["weight_kg"] for r in weights]},
        calories={
            "labels": [d.isoformat() for d in days],
            "values": [cals[d] for d in days],
            "goal": user["calorie_goal"],
        },
        macros={
            "protein": macros["protein"],
            "carbs": macros["carbs"],
            "fat": macros["fat"],
            "goals": {"protein": user["protein_goal"], "carbs": user["carbs_goal"], "fat": user["fat_goal"]},
        },
        recent_prs=recent_prs,
        recent_workouts=recent_workouts,
        checkin=checkin,
    )


@bp.post("/weights")
@login_required
def log_weight():
    data = json_body()
    weight = clean_number(data, "weight_kg", 20, 400, "Weight")
    day = clean_date(data, "logged_on")
    execute(
        "INSERT INTO body_weights (user_id, weight_kg, logged_on) VALUES (%s, %s, %s) "
        "ON DUPLICATE KEY UPDATE weight_kg = VALUES(weight_kg)",
        (g.user["id"], weight, day),
    )
    return jsonify(ok=True), 201


@bp.post("/workouts")
@login_required
def log_workout():
    data = json_body()
    values = (
        g.user["id"],
        clean_text(data, "name", "Workout name", 120),
        clean_choice(data, "workout_type", WORKOUT_TYPES, "Type", required=False, default="Strength"),
        clean_date(data, "performed_on"),
        clean_number(data, "duration_min", 1, 600, "Duration", integer=True),
        clean_number(data, "calories_burned", 0, 5000, "Calories burned", required=False, integer=True),
        clean_text(data, "notes", "Notes", 500, required=False),
    )
    new_id = execute(
        "INSERT INTO workouts (user_id, name, workout_type, performed_on, duration_min, calories_burned, notes) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        values,
    )
    return jsonify(id=new_id), 201


@bp.delete("/workouts/<int:workout_id>")
@login_required
def delete_workout(workout_id):
    execute("DELETE FROM workouts WHERE id = %s AND user_id = %s", (workout_id, g.user["id"]))
    return jsonify(ok=True)


@bp.get("/meta")
@login_required
def meta():
    return jsonify(workout_types=WORKOUT_TYPES)
