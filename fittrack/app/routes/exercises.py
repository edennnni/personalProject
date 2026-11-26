import pymysql
from flask import Blueprint, g, jsonify, request

from ..auth import login_required
from ..db import execute, query
from ..utils import ApiError, clean_choice, clean_text, json_body

bp = Blueprint("exercises", __name__, url_prefix="/api/exercises")

MUSCLE_GROUPS = ["Chest", "Back", "Legs", "Glutes", "Shoulders", "Arms", "Core", "Cardio"]
EQUIPMENT = ["Barbell", "Dumbbell", "Machine", "Cable", "Bodyweight", "Kettlebell", "Cardio Machine"]
DIFFICULTIES = ["beginner", "intermediate", "advanced"]


def _serialize(row):
    steps = [s.strip() for s in (row.get("instructions") or "").split("|") if s.strip()]
    return {**row, "instructions": steps, "is_custom": row["created_by"] is not None}


@bp.get("")
@login_required
def list_exercises():
    clauses, args = [], [g.user["id"]]
    q = request.args.get("q", "").strip()
    if q:
        clauses.append("(e.name LIKE %s OR e.description LIKE %s)")
        args += [f"%{q}%", f"%{q}%"]
    for column, param in (("muscle_group", "muscle"), ("equipment", "equipment"), ("difficulty", "difficulty")):
        value = request.args.get(param, "").strip()
        if value:
            clauses.append(f"e.{column} = %s")
            args.append(value)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = query(
        "SELECT e.id, e.name, e.muscle_group, e.equipment, e.difficulty, e.description, e.instructions, e.created_by, "
        "(SELECT MAX(l.est_1rm) FROM lifts l WHERE l.user_id = %s AND l.exercise_id = e.id) AS my_best "
        f"FROM exercises e {where} ORDER BY e.name LIMIT 300",
        args,
    )
    return jsonify(
        exercises=[_serialize(r) for r in rows],
        filters={"muscles": MUSCLE_GROUPS, "equipment": EQUIPMENT, "difficulties": DIFFICULTIES},
    )


@bp.get("/<int:exercise_id>")
@login_required
def get_exercise(exercise_id):
    row = query(
        "SELECT id, name, muscle_group, equipment, difficulty, description, instructions, created_by "
        "FROM exercises WHERE id = %s",
        (exercise_id,),
        one=True,
    )
    if not row:
        raise ApiError("Exercise not found.", 404)
    best = query(
        "SELECT weight_kg, reps, est_1rm, achieved_on FROM lifts WHERE user_id = %s AND exercise_id = %s "
        "ORDER BY est_1rm DESC, achieved_on DESC LIMIT 1",
        (g.user["id"], exercise_id),
        one=True,
    )
    return jsonify(exercise=_serialize(row), best=best)


@bp.post("")
@login_required
def create_exercise():
    data = json_body()
    steps = data.get("instructions")
    if isinstance(steps, list):
        steps = [str(s).strip() for s in steps if str(s).strip()]
    elif isinstance(steps, str):
        steps = [s.strip() for s in steps.splitlines() if s.strip()]
    else:
        steps = []
    if len(steps) > 12 or any(len(s) > 300 or "|" in s for s in steps):
        raise ApiError("Keep to 12 steps of up to 300 characters each (no | characters).")
    try:
        new_id = execute(
            "INSERT INTO exercises (name, muscle_group, equipment, difficulty, description, instructions, created_by) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                clean_text(data, "name", "Name", 120),
                clean_choice(data, "muscle_group", MUSCLE_GROUPS, "Muscle group"),
                clean_choice(data, "equipment", EQUIPMENT, "Equipment"),
                clean_choice(data, "difficulty", DIFFICULTIES, "Difficulty", required=False, default="beginner"),
                clean_text(data, "description", "Description", 500, required=False, default=""),
                "|".join(steps) or None,
                g.user["id"],
            ),
        )
    except pymysql.err.IntegrityError:
        raise ApiError("An exercise with that name already exists.", 409)
    return jsonify(id=new_id), 201


@bp.delete("/<int:exercise_id>")
@login_required
def delete_exercise(exercise_id):
    row = query("SELECT created_by FROM exercises WHERE id = %s", (exercise_id,), one=True)
    if not row:
        raise ApiError("Exercise not found.", 404)
    if row["created_by"] != g.user["id"] and g.user["role"] != "admin":
        raise ApiError("You can only delete exercises you created.", 403)
    try:
        execute("DELETE FROM exercises WHERE id = %s", (exercise_id,))
    except pymysql.err.IntegrityError:
        raise ApiError("This exercise has logged lifts and can't be deleted.", 409)
    return jsonify(ok=True)
