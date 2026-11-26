#!/usr/bin/env bash
# Starts a project-local MariaDB (MySQL protocol), prepares the schema and runs Flask.
# Set MYSQL_EXTERNAL=1 to skip the local server and use your own MySQL via MYSQL_* variables.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PY="$ROOT/.venv/bin/python"
export MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
export MYSQL_PORT="${MYSQL_PORT:-3306}"
export PORT="${PORT:-5000}"

if [ -z "${MYSQL_EXTERNAL:-}" ]; then
  MYSQL_DIR="$ROOT/.mysql"
  DATA="$MYSQL_DIR/data"
  SOCK="$MYSQL_DIR/mysql.sock"
  mkdir -p "$MYSQL_DIR"

  if [ ! -d "$DATA/mysql" ]; then
    echo "[fittrack] Initialising MySQL data directory..."
    mariadb-install-db --datadir="$DATA" --auth-root-authentication-method=normal --skip-test-db >/dev/null
  fi

  if [ ! -S "$SOCK" ] || ! "$PY" -c "import pymysql,sys; pymysql.connect(unix_socket='$SOCK', user='root')" 2>/dev/null; then
    rm -f "$SOCK"
    echo "[fittrack] Starting MySQL on port $MYSQL_PORT..."
    mariadbd --datadir="$DATA" --socket="$SOCK" --port="$MYSQL_PORT" --bind-address=127.0.0.1 \
      --pid-file="$MYSQL_DIR/mysql.pid" --log-error="$MYSQL_DIR/error.log" >/dev/null 2>&1 &
  fi
  "$PY" scripts/bootstrap_db.py "$SOCK"
fi

FLASK_APP=run.py "$PY" -m flask init-db
export FITTRACK_EMBEDDED="${FITTRACK_EMBEDDED:-1}"
echo "[fittrack] Serving on http://0.0.0.0:$PORT"
exec "$PY" run.py
