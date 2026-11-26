"""Create the FitTrack database and application user on a local MariaDB/MySQL server.

Used by scripts/dev.sh against the project-local server (root over its unix socket).
For a managed MySQL, create the database and user yourself and set the MYSQL_* variables.
"""
import os
import sys
import time

import pymysql

socket = sys.argv[1]
database = os.environ.get("MYSQL_DATABASE", "fittrack")
user = os.environ.get("MYSQL_USER", "fittrack")
password = os.environ.get("MYSQL_PASSWORD", "fittrack")

conn = None
for _ in range(60):
    try:
        conn = pymysql.connect(unix_socket=socket, user="root", autocommit=True)
        break
    except pymysql.err.OperationalError:
        time.sleep(0.5)
if conn is None:
    sys.exit("Could not connect to the local MySQL server.")

with conn.cursor() as cur:
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    for host in ("localhost", "127.0.0.1", "%"):
        cur.execute(f"CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (user, host, password))
        cur.execute(f"GRANT ALL PRIVILEGES ON `{database}`.* TO %s@%s", (user, host))
    cur.execute("FLUSH PRIVILEGES")
print(f"Database '{database}' ready.")
