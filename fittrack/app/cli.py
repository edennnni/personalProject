from pathlib import Path

import click

from .db import get_db

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"


def apply_schema():
    lines = [ln for ln in SCHEMA_PATH.read_text().splitlines() if not ln.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    with get_db().cursor() as cur:
        for statement in statements:
            cur.execute(statement)
    return len(statements)


def register(app):
    @app.cli.command("init-db")
    @click.option("--demo/--no-demo", default=True, help="Seed demo accounts with sample history.")
    def init_db(demo):
        """Create tables, load reference data and (optionally) demo accounts."""
        from .seed import seed_demo, seed_reference

        click.echo(f"Applied {apply_schema()} schema statements.")
        seed_reference()
        click.echo("Reference data ready (exercises, foods).")
        if demo and seed_demo():
            click.echo("Demo accounts created: demo@fittrack.local / demo1234, admin@fittrack.local / admin1234")

    @app.cli.command("create-admin")
    @click.argument("email")
    @click.argument("name")
    @click.password_option()
    def create_admin(email, name, password):
        """Create a staff account that can open the check-in kiosk."""
        from werkzeug.security import generate_password_hash

        from .db import execute

        execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (%s, %s, %s, 'admin')",
            (name, email.lower(), generate_password_hash(password)),
        )
        click.echo(f"Admin {email} created.")
