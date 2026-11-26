from datetime import timedelta

from flask import Blueprint, g, jsonify, request

from ..auth import login_required
from ..db import execute, query
from ..utils import ApiError, clean_choice, clean_date, clean_number, clean_text, date_arg, json_body

bp = Blueprint("nutrition", __name__, url_prefix="/api/nutrition")

MEAL_TYPES = ["breakfast", "lunch", "dinner", "snack"]


@bp.get("")
@login_required
def day_log():
    day = date_arg("date")
    uid = g.user["id"]
    meals = query(
        "SELECT id, meal_type, name, servings, calories, protein, carbs, fat FROM meals "
        "WHERE user_id = %s AND logged_on = %s ORDER BY id",
        (uid, day),
    )
    totals = {k: round(sum(float(m[k]) for m in meals), 1) for k in ("calories", "protein", "carbs", "fat")}

    start = day - timedelta(days=6)
    per_day = {start + timedelta(days=i): 0 for i in range(7)}
    for row in query(
        "SELECT logged_on, SUM(calories) AS c FROM meals WHERE user_id = %s AND logged_on BETWEEN %s AND %s GROUP BY logged_on",
        (uid, start, day),
    ):
        per_day[row["logged_on"]] = int(row["c"])

    user = g.user
    return jsonify(
        date=day,
        meals=meals,
        totals=totals,
        goals={
            "calories": user["calorie_goal"],
            "protein": user["protein_goal"],
            "carbs": user["carbs_goal"],
            "fat": user["fat_goal"],
        },
        week={"labels": [d.isoformat() for d in per_day], "values": list(per_day.values())},
    )


@bp.get("/foods")
@login_required
def search_foods():
    q = request.args.get("q", "").strip()
    if q:
        rows = query(
            "SELECT id, name, serving_label, calories, protein, carbs, fat FROM foods WHERE name LIKE %s ORDER BY name LIMIT 30",
            (f"%{q}%",),
        )
    else:
        rows = query("SELECT id, name, serving_label, calories, protein, carbs, fat FROM foods ORDER BY name LIMIT 30")
    return jsonify(foods=rows)


@bp.post("/meals")
@login_required
def add_meal():
    data = json_body()
    meal_type = clean_choice(data, "meal_type", MEAL_TYPES, "Meal")
    servings = clean_number(data, "servings", 0.1, 50, "Servings")
    day = clean_date(data, "logged_on")

    food_id = data.get("food_id")
    if food_id:
        food = query("SELECT * FROM foods WHERE id = %s", (food_id,), one=True)
        if not food:
            raise ApiError("Food not found.", 404)
        name, per = food["name"], food
    else:
        name = clean_text(data, "name", "Food name", 120)
        per = {
            "calories": clean_number(data, "calories", 0, 5000, "Calories"),
            "protein": clean_number(data, "protein", 0, 500, "Protein", required=False, default=0),
            "carbs": clean_number(data, "carbs", 0, 1000, "Carbs", required=False, default=0),
            "fat": clean_number(data, "fat", 0, 500, "Fat", required=False, default=0),
        }

    new_id = execute(
        "INSERT INTO meals (user_id, meal_type, name, servings, calories, protein, carbs, fat, logged_on) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            g.user["id"],
            meal_type,
            name,
            servings,
            round(float(per["calories"]) * servings),
            round(float(per["protein"]) * servings, 1),
            round(float(per["carbs"]) * servings, 1),
            round(float(per["fat"]) * servings, 1),
            day,
        ),
    )
    return jsonify(id=new_id), 201


@bp.delete("/meals/<int:meal_id>")
@login_required
def delete_meal(meal_id):
    execute("DELETE FROM meals WHERE id = %s AND user_id = %s", (meal_id, g.user["id"]))
    return jsonify(ok=True)
