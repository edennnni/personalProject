import pymysql
import pymysql.cursors
from flask import current_app, g


def connect(database=True):
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["MYSQL_HOST"],
        port=cfg["MYSQL_PORT"],
        user=cfg["MYSQL_USER"],
        password=cfg["MYSQL_PASSWORD"],
        database=cfg["MYSQL_DATABASE"] if database else None,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout=5,
    )


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, args=(), one=False):
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        rows = cur.fetchall()
    if one:
        return rows[0] if rows else None
    return list(rows)


def execute(sql, args=()):
    """Run a write statement and return the new row id (0 if none)."""
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.lastrowid


def executemany(sql, rows):
    with get_db().cursor() as cur:
        cur.executemany(sql, rows)


def init_app(app):
    app.teardown_appcontext(close_db)
