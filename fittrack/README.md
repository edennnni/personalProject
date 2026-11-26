# FitTrack

Fitness management system built with Flask, MySQL, vanilla JS and Chart.js.

## Features
- Dashboard: weekly goals, streak, training volume, macros, weight trend
- Exercise library with muscle-group / equipment filters
- Personal records with Epley estimated 1RM
- Nutrition tracking with calorie and macro goals
- QR gym check-in: a staff kiosk shows a rotating signed QR; scanning toggles clock in / clock out
- Session-based auth (hashed passwords, CSRF-protected API)

## Run locally
```bash
cd fittrack
bash scripts/dev.sh        # starts a local MariaDB/MySQL if needed, seeds data, runs Flask on :5000
```

To use your own MySQL server, set `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`
and `SECRET_KEY`, then:

```bash
pip install -r requirements.txt
python scripts/bootstrap_db.py
python run.py
```

## Demo accounts
- Member: `demo@fittrack.local` / `demo1234`
- Staff (kiosk): `admin@fittrack.local` / `admin1234`

Change these and `SECRET_KEY` before deploying.

## Structure
- `app/routes/` JSON APIs (auth, dashboard, exercises, records, nutrition, checkin) and pages
- `app/templates/`, `app/static/` frontend (Fetch API + Chart.js)
- `schema.sql` MySQL schema, `app/seed.py` demo data
