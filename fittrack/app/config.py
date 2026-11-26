import os
from datetime import timedelta


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-change-me")

    MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER = os.environ.get("MYSQL_USER", "fittrack")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "fittrack")
    MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "fittrack")

    # QR tokens shown on the gym kiosk rotate frequently and expire quickly.
    CHECKIN_TOKEN_TTL = int(os.environ.get("CHECKIN_TOKEN_TTL", "120"))
    CHECKIN_MIN_GAP_SECONDS = int(os.environ.get("CHECKIN_MIN_GAP_SECONDS", "8"))
    STALE_SESSION_HOURS = 12

    TEMPLATES_AUTO_RELOAD = True
    JSON_SORT_KEYS = False
    MAX_CONTENT_LENGTH = 256 * 1024

    PERMANENT_SESSION_LIFETIME = timedelta(days=14)
    SESSION_COOKIE_NAME = "fittrack_session"
    SESSION_COOKIE_HTTPONLY = True

    # When the app is shown inside a cross-site iframe (e.g. a hosted preview)
    # the session cookie must be SameSite=None; Secure; Partitioned.
    if os.environ.get("FITTRACK_EMBEDDED") == "1":
        SESSION_COOKIE_SAMESITE = "None"
        SESSION_COOKIE_SECURE = True
        SESSION_COOKIE_PARTITIONED = True
    else:
        SESSION_COOKIE_SAMESITE = "Lax"
        SESSION_COOKIE_SECURE = os.environ.get("FITTRACK_SECURE_COOKIES") == "1"
