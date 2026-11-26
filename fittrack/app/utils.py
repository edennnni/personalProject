import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from flask import request
from flask.json.provider import DefaultJSONProvider


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


class AppJSONProvider(DefaultJSONProvider):
    """Serialise Decimal as numbers, dates as ISO strings and datetimes as UTC."""

    sort_keys = False

    @staticmethod
    def default(o):
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, datetime):
            return o.isoformat() + "Z"
        if isinstance(o, date):
            return o.isoformat()
        return DefaultJSONProvider.default(o)


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def week_start(d):
    return d - timedelta(days=d.weekday())


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Expected a JSON object body.")
    return data


def clean_text(data, key, label=None, max_len=200, required=True, default=None):
    label = label or key.replace("_", " ").capitalize()
    value = data.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ApiError(f"{label} is required.")
        return default
    if not isinstance(value, str):
        raise ApiError(f"{label} must be text.")
    value = value.strip()
    if len(value) > max_len:
        raise ApiError(f"{label} must be at most {max_len} characters.")
    return value


def clean_choice(data, key, choices, label=None, required=True, default=None):
    label = label or key.replace("_", " ").capitalize()
    value = data.get(key)
    if value in (None, ""):
        if required:
            raise ApiError(f"{label} is required.")
        return default
    if value not in choices:
        raise ApiError(f"{label} must be one of: {', '.join(choices)}.")
    return value


def clean_number(data, key, lo, hi, label=None, required=True, integer=False, default=None):
    label = label or key.replace("_", " ").capitalize()
    value = data.get(key)
    if value is None or value == "":
        if required:
            raise ApiError(f"{label} is required.")
        return default
    if isinstance(value, bool):
        raise ApiError(f"{label} must be a number.")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ApiError(f"{label} must be a number.")
    if not math.isfinite(number):
        raise ApiError(f"{label} must be a number.")
    if number < lo or number > hi:
        raise ApiError(f"{label} must be between {lo:g} and {hi:g}.")
    return int(round(number)) if integer else round(number, 2)


def parse_date(value, label="Date"):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ApiError(f"{label} must be a valid date (YYYY-MM-DD).")


def clean_date(data, key="logged_on", label="Date", allow_future_days=1):
    value = data.get(key)
    if value in (None, ""):
        return date.today()
    parsed = parse_date(value, label)
    if parsed > date.today() + timedelta(days=allow_future_days):
        raise ApiError(f"{label} cannot be in the future.")
    if parsed < date(2000, 1, 1):
        raise ApiError(f"{label} is too far in the past.")
    return parsed


def date_arg(name="date"):
    value = request.args.get(name)
    return parse_date(value) if value else date.today()
