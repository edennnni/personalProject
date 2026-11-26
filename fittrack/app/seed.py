"""Reference data (exercises, foods) and demo accounts with realistic history."""
import random
from datetime import date, datetime, timedelta

from werkzeug.security import generate_password_hash

from .db import execute, executemany, query
from .routes.records import estimate_1rm, recompute_pr_flags
from .utils import utcnow

# name, muscle, equipment, difficulty, description, steps separated by "|"
EXERCISES = [
    ("Barbell Bench Press", "Chest", "Barbell", "intermediate", "The classic horizontal press for chest, front delts and triceps.",
     "Lie on the bench with eyes under the bar and feet planted.|Grip slightly wider than shoulders, unrack and brace.|Lower the bar to mid-chest under control.|Press up and slightly back until elbows lock out."),
    ("Incline Dumbbell Press", "Chest", "Dumbbell", "intermediate", "Targets the upper chest with a deeper range of motion.",
     "Set the bench to 30 degrees and sit back with dumbbells on thighs.|Kick the weights up and press to lockout.|Lower until elbows are just below the bench line.|Drive up without letting the dumbbells drift apart."),
    ("Cable Fly", "Chest", "Cable", "beginner", "Constant-tension isolation for the chest.",
     "Set pulleys at shoulder height and step forward in a split stance.|Keep a slight bend in the elbows.|Sweep the handles together in a hugging arc.|Return slowly until you feel a chest stretch."),
    ("Push-Up", "Chest", "Bodyweight", "beginner", "A foundational pressing movement you can do anywhere.",
     "Hands just outside shoulders, body in a straight line.|Lower your chest to the floor with elbows at 45 degrees.|Press back up without sagging the hips."),
    ("Chest Dip", "Chest", "Bodyweight", "advanced", "Lean-forward dips that hammer the lower chest and triceps.",
     "Support yourself on the bars and lean the torso forward.|Lower until upper arms are parallel to the floor.|Press up to lockout keeping the lean."),
    ("Machine Chest Press", "Chest", "Machine", "beginner", "A stable pressing option for high-rep or beginner work.",
     "Adjust the seat so handles line up with mid-chest.|Press forward until arms are nearly straight.|Return slowly without letting the stack touch."),
    ("Deadlift", "Back", "Barbell", "advanced", "The ultimate full-body pull from the floor.",
     "Stand with the bar over mid-foot, hinge and grip just outside the legs.|Pull the slack out of the bar and brace your core.|Push the floor away, keeping the bar against your legs.|Lock out hips and knees together, then lower with control."),
    ("Pull-Up", "Back", "Bodyweight", "intermediate", "The benchmark vertical pull for lats and biceps.",
     "Hang from the bar with an overhand grip just wider than shoulders.|Pull your chest toward the bar, driving elbows down.|Lower to a full hang each rep."),
    ("Barbell Row", "Back", "Barbell", "intermediate", "Heavy horizontal pull for lats, rhomboids and spinal erectors.",
     "Hinge to roughly 45 degrees with a flat back.|Pull the bar to your lower ribs.|Squeeze the shoulder blades, then lower under control."),
    ("Lat Pulldown", "Back", "Cable", "beginner", "A scalable vertical pull for lat development.",
     "Grip the bar just wider than shoulders and lock thighs under the pads.|Lean back slightly and pull to the upper chest.|Control the bar back up to a full stretch."),
    ("Seated Cable Row", "Back", "Cable", "beginner", "Horizontal pull with constant tension.",
     "Sit tall with a neutral grip and slight knee bend.|Pull the handle to your navel.|Pause, then extend your arms without rounding."),
    ("Single-Arm Dumbbell Row", "Back", "Dumbbell", "beginner", "Unilateral row that fixes left-right imbalances.",
     "Place one hand and knee on a bench.|Pull the dumbbell toward your hip.|Lower to a full stretch and repeat."),
    ("Back Squat", "Legs", "Barbell", "intermediate", "The king of lower-body strength.",
     "Set the bar on your upper back and unrack.|Brace, sit down and back until thighs pass parallel.|Drive up through mid-foot keeping knees tracking over toes."),
    ("Front Squat", "Legs", "Barbell", "advanced", "Quad-dominant squat with an upright torso.",
     "Rest the bar on your front delts with elbows high.|Squat straight down keeping the chest tall.|Stand up by driving elbows to the ceiling."),
    ("Leg Press", "Legs", "Machine", "beginner", "Heavy quad and glute work with back support.",
     "Place feet shoulder-width on the platform.|Lower until knees reach about 90 degrees.|Press away without locking knees hard."),
    ("Romanian Deadlift", "Legs", "Barbell", "intermediate", "Hip hinge that loads the hamstrings and glutes.",
     "Hold the bar at hip height with soft knees.|Push hips back, sliding the bar down the thighs.|Stop at a deep hamstring stretch, then drive hips forward."),
    ("Walking Lunge", "Legs", "Dumbbell", "intermediate", "Dynamic single-leg work for quads and glutes.",
     "Hold dumbbells at your sides.|Step long and lower the back knee toward the floor.|Push through the front foot into the next step."),
    ("Bulgarian Split Squat", "Legs", "Dumbbell", "advanced", "Brutally effective single-leg squat.",
     "Rest the rear foot on a bench behind you.|Lower straight down until the front thigh is parallel.|Drive up through the front heel."),
    ("Leg Extension", "Legs", "Machine", "beginner", "Quad isolation.",
     "Align your knees with the machine pivot.|Extend until legs are straight and squeeze.|Lower slowly."),
    ("Seated Leg Curl", "Legs", "Machine", "beginner", "Hamstring isolation.",
     "Set the pad just above your heels.|Curl the weight down and back.|Return with a slow negative."),
    ("Standing Calf Raise", "Legs", "Machine", "beginner", "Builds the gastrocnemius.",
     "Place the balls of your feet on the platform.|Rise as high as possible and pause.|Lower to a deep stretch."),
    ("Hip Thrust", "Glutes", "Barbell", "intermediate", "The best direct glute builder.",
     "Sit with your upper back against a bench and the bar over your hips.|Drive through your heels to full hip extension.|Squeeze at the top and lower under control."),
    ("Cable Kickback", "Glutes", "Cable", "beginner", "Glute isolation with an ankle strap.",
     "Attach the strap and face the stack.|Kick straight back, squeezing the glute.|Return slowly without swinging."),
    ("Overhead Press", "Shoulders", "Barbell", "intermediate", "Strict vertical press for the shoulders and triceps.",
     "Grip just outside shoulders with the bar on your front delts.|Squeeze glutes and press the bar overhead.|Move your head through at the top and lock out."),
    ("Dumbbell Lateral Raise", "Shoulders", "Dumbbell", "beginner", "Builds the side delts for width.",
     "Hold dumbbells at your sides with a slight elbow bend.|Raise arms out to shoulder height.|Lower slowly, no swinging."),
    ("Arnold Press", "Shoulders", "Dumbbell", "intermediate", "A rotating press hitting all three delt heads.",
     "Start with palms facing you at chest height.|Rotate palms outward as you press overhead.|Reverse the motion on the way down."),
    ("Face Pull", "Shoulders", "Cable", "beginner", "Rear delt and upper-back health staple.",
     "Set the rope at upper-chest height.|Pull to your face, flaring the elbows.|Squeeze, then return slowly."),
    ("Rear Delt Fly", "Shoulders", "Dumbbell", "beginner", "Isolates the posterior deltoid.",
     "Hinge forward with dumbbells hanging.|Raise arms out to the sides.|Lower under control."),
    ("Barbell Curl", "Arms", "Barbell", "beginner", "Classic mass builder for the biceps.",
     "Stand tall with an underhand shoulder-width grip.|Curl the bar to your shoulders without swinging.|Lower fully each rep."),
    ("Hammer Curl", "Arms", "Dumbbell", "beginner", "Targets the brachialis and forearms.",
     "Hold dumbbells with palms facing each other.|Curl up keeping elbows pinned.|Lower slowly."),
    ("Triceps Pushdown", "Arms", "Cable", "beginner", "Isolation for the triceps.",
     "Grip the bar or rope with elbows at your sides.|Press down to full extension.|Control the return."),
    ("Skull Crusher", "Arms", "Barbell", "intermediate", "Lying triceps extension.",
     "Lie back holding the bar over your chest.|Bend only the elbows to lower toward the forehead.|Extend back to the start."),
    ("Close-Grip Bench Press", "Arms", "Barbell", "intermediate", "Bench variation that shifts load to the triceps.",
     "Grip shoulder-width and keep elbows tucked.|Lower to the lower chest.|Press to lockout."),
    ("Plank", "Core", "Bodyweight", "beginner", "Isometric trunk stability.",
     "Forearms under shoulders, body in a straight line.|Brace abs and squeeze glutes.|Hold without letting the hips drop."),
    ("Hanging Leg Raise", "Core", "Bodyweight", "advanced", "Lower-ab and hip flexor strength.",
     "Hang from a bar with a firm grip.|Raise straight legs to hip height or higher.|Lower without swinging."),
    ("Cable Crunch", "Core", "Cable", "intermediate", "Weighted spinal flexion for the abs.",
     "Kneel under a high pulley holding the rope at your head.|Crunch your ribs toward your pelvis.|Return with control."),
    ("Ab Wheel Rollout", "Core", "Bodyweight", "advanced", "A brutal anti-extension core exercise.",
     "Kneel and grip the wheel under your shoulders.|Roll forward as far as you can keep your back flat.|Pull back using your abs."),
    ("Russian Twist", "Core", "Bodyweight", "beginner", "Rotational core work.",
     "Sit with knees bent and lean back slightly.|Rotate your torso side to side.|Keep the chest tall."),
    ("Kettlebell Swing", "Cardio", "Kettlebell", "intermediate", "Explosive hip hinge for conditioning and posterior chain.",
     "Hike the bell back between your legs.|Snap the hips forward to float the bell to chest height.|Let it fall and hinge back into the next rep."),
    ("Treadmill Run", "Cardio", "Cardio Machine", "beginner", "Steady-state or interval running.",
     "Start with a 5 minute warm-up walk.|Settle into a conversational pace.|Cool down for 5 minutes."),
    ("Rowing Machine", "Cardio", "Cardio Machine", "beginner", "Full-body low-impact conditioning.",
     "Drive with the legs first, then lean back, then pull the handle.|Reverse the sequence on the way back.|Aim for a steady 24 strokes per minute."),
    ("Jump Rope", "Cardio", "Bodyweight", "beginner", "Simple, effective conditioning and coordination.",
     "Keep elbows close and turn the rope from the wrists.|Land softly on the balls of your feet.|Build up in 30-second rounds."),
]

# name, serving, kcal, protein, carbs, fat, meal tag (b/l/d/s) used for demo data
FOODS = [
    ("Oatmeal with milk", "1 bowl (250g)", 280, 12, 45, 6, "b"),
    ("Scrambled eggs", "3 eggs", 270, 18, 2, 20, "b"),
    ("Greek yogurt", "200g", 130, 20, 8, 2, "b"),
    ("Whole wheat toast", "2 slices", 160, 8, 28, 2, "b"),
    ("Banana", "1 medium", 105, 1.3, 27, 0.4, "b"),
    ("Avocado", "1/2 fruit", 120, 1.5, 6, 11, "b"),
    ("Chicken breast, grilled", "150g", 248, 46, 0, 5, "l"),
    ("Brown rice, cooked", "1 cup", 215, 5, 45, 2, "l"),
    ("White rice, cooked", "1 cup", 205, 4.3, 45, 0.4, "l"),
    ("Quinoa, cooked", "1 cup", 222, 8, 39, 3.5, "l"),
    ("Tuna, canned", "1 can (140g)", 120, 26, 0, 1, "l"),
    ("Turkey sandwich", "1 sandwich", 350, 25, 38, 9, "l"),
    ("Mixed salad with olive oil", "1 bowl", 120, 2, 8, 9, "l"),
    ("Lentil soup", "1 bowl", 230, 18, 40, 1, "l"),
    ("Salmon fillet", "150g", 310, 34, 0, 18, "d"),
    ("Lean beef mince", "150g", 280, 36, 0, 15, "d"),
    ("Sweet potato", "1 medium", 112, 2, 26, 0.1, "d"),
    ("Broccoli, steamed", "1 cup", 55, 3.7, 11, 0.6, "d"),
    ("Pasta, cooked", "1.5 cups", 330, 12, 65, 2, "d"),
    ("Tofu stir fry", "1 plate", 320, 20, 25, 15, "d"),
    ("Burrito bowl", "1 bowl", 650, 38, 70, 22, "d"),
    ("Protein shake", "1 scoop + water", 120, 24, 3, 1.5, "s"),
    ("Almonds", "30g", 175, 6, 6, 15, "s"),
    ("Apple", "1 medium", 95, 0.5, 25, 0.3, "s"),
    ("Cottage cheese", "150g", 150, 17, 5, 6, "s"),
    ("Protein bar", "1 bar", 210, 20, 22, 7, "s"),
    ("Rice cakes with peanut butter", "2 cakes", 230, 8, 22, 12, "s"),
]

# Demo training split: weekday -> [(exercise, base kg, gain over 10 weeks)]
SPLIT = {
    0: ("Push Day", [("Barbell Bench Press", 70, 10), ("Overhead Press", 42.5, 7.5), ("Incline Dumbbell Press", 26, 4)]),
    1: ("Pull Day", [("Deadlift", 120, 20), ("Barbell Row", 65, 10), ("Lat Pulldown", 60, 8)]),
    3: ("Leg Day", [("Back Squat", 100, 15), ("Romanian Deadlift", 90, 12.5), ("Hip Thrust", 110, 20)]),
    4: ("Upper Body", [("Overhead Press", 40, 7.5), ("Barbell Curl", 30, 5), ("Lat Pulldown", 57.5, 8)]),
}


def seed_reference():
    if not query("SELECT id FROM exercises LIMIT 1"):
        executemany(
            "INSERT IGNORE INTO exercises (name, muscle_group, equipment, difficulty, description, instructions) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [(n, m, e, d, desc, steps) for n, m, e, d, desc, steps in EXERCISES],
        )
    if not query("SELECT id FROM foods LIMIT 1"):
        executemany(
            "INSERT IGNORE INTO foods (name, serving_label, calories, protein, carbs, fat) VALUES (%s, %s, %s, %s, %s, %s)",
            [f[:6] for f in FOODS],
        )


def _round_plate(kg):
    return round(kg / 2.5) * 2.5


def seed_demo(days=70):
    """Create the admin and demo accounts if no users exist yet."""
    if query("SELECT id FROM users LIMIT 1"):
        return False
    rng = random.Random(42)
    today = date.today()

    execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (%s, %s, %s, 'admin')",
        ("Alex Coach", "admin@fittrack.local", generate_password_hash("admin1234")),
    )
    uid = execute(
        "INSERT INTO users (name, email, password_hash, height_cm, goal_weight_kg, calorie_goal, protein_goal, carbs_goal, fat_goal, weekly_workout_goal) "
        "VALUES (%s, %s, %s, 180, 78, 2500, 170, 270, 75, 4)",
        ("Jordan Demo", "demo@fittrack.local", generate_password_hash("demo1234")),
    )

    exercise_ids = {r["name"]: r["id"] for r in query("SELECT id, name FROM exercises")}
    foods_by_tag = {}
    food_rows = {r["name"]: r for r in query("SELECT * FROM foods")}
    for name, *_rest, tag in FOODS:
        foods_by_tag.setdefault(tag, []).append(food_rows[name])

    touched = set()
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        progress = (days - 1 - offset) / (days - 1)

        if offset % 2 == 0:
            weight = 84.6 - 3.4 * progress + rng.uniform(-0.4, 0.4)
            execute("INSERT INTO body_weights (user_id, weight_kg, logged_on) VALUES (%s, %s, %s)", (uid, round(weight, 1), day))

        plan = SPLIT.get(day.weekday())
        saturday_extra = day.weekday() == 5 and rng.random() < 0.5
        if (plan and rng.random() > 0.1) or saturday_extra:
            if saturday_extra and not plan:
                name, lifts = "Conditioning", []
                kind, duration = "HIIT", rng.randint(30, 45)
            else:
                name, lifts = plan
                kind, duration = "Strength", rng.randint(50, 80)
            execute(
                "INSERT INTO workouts (user_id, name, workout_type, performed_on, duration_min, calories_burned) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (uid, name, kind, day, duration, int(duration * rng.uniform(5.5, 7.5))),
            )
            for exercise, base, gain in lifts:
                top = _round_plate(base + gain * progress + rng.choice([0, 0, 2.5, -2.5]))
                for reps, factor in rng.choice([[(5, 1.0), (8, 0.88)], [(3, 1.06), (6, 0.93)], [(5, 1.0), (5, 0.95)]]):
                    w = _round_plate(top * factor)
                    execute(
                        "INSERT INTO lifts (user_id, exercise_id, weight_kg, reps, est_1rm, achieved_on) VALUES (%s, %s, %s, %s, %s, %s)",
                        (uid, exercise_ids[exercise], w, reps, estimate_1rm(w, reps), day),
                    )
                touched.add(exercise_ids[exercise])

            start = datetime(day.year, day.month, day.day, rng.randint(17, 19), rng.randint(0, 59))
            end = start + timedelta(minutes=duration + rng.randint(5, 15))
            if day == today and end > utcnow():
                end = None
            execute(
                "INSERT INTO checkins (user_id, checked_in_at, checked_out_at) VALUES (%s, %s, %s)",
                (uid, start, end),
            )

        if offset < 21:
            for meal_type, tag, count in (("breakfast", "b", 2), ("lunch", "l", 2), ("dinner", "d", 2), ("snack", "s", 2)):
                for food in rng.sample(foods_by_tag[tag], count):
                    servings = rng.choice([1, 1, 1.5])
                    execute(
                        "INSERT INTO meals (user_id, meal_type, name, servings, calories, protein, carbs, fat, logged_on) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        (
                            uid, meal_type, food["name"], servings,
                            round(float(food["calories"]) * servings), round(float(food["protein"]) * servings, 1),
                            round(float(food["carbs"]) * servings, 1), round(float(food["fat"]) * servings, 1), day,
                        ),
                    )

    # Make sure a demo session isn't left open from a previous seed.
    execute("DELETE FROM checkins WHERE user_id = %s AND checked_out_at IS NULL", (uid,))
    for exercise_id in touched:
        recompute_pr_flags(uid, exercise_id)
    return True
