from flask import Blueprint, g, redirect, render_template, request, url_for

from ..auth import admin_required, login_required

bp = Blueprint("pages", __name__)


@bp.get("/")
def index():
    return redirect(url_for("pages.dashboard" if g.user else "pages.login"))


@bp.get("/login")
def login():
    if g.user:
        return redirect(url_for("pages.dashboard"))
    return render_template("login.html")


@bp.get("/register")
def register():
    if g.user:
        return redirect(url_for("pages.dashboard"))
    return render_template("register.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


@bp.get("/exercises")
@login_required
def exercises():
    return render_template("exercises.html")


@bp.get("/records")
@login_required
def records():
    return render_template("records.html")


@bp.get("/nutrition")
@login_required
def nutrition():
    return render_template("nutrition.html")


@bp.get("/checkin")
@login_required
def checkin():
    return render_template("checkin.html")


@bp.get("/scan")
@login_required
def scan():
    return render_template("scan.html", token=request.args.get("t", ""))


@bp.get("/kiosk")
@admin_required
def kiosk():
    return render_template("kiosk.html")


@bp.get("/settings")
@login_required
def settings():
    return render_template("settings.html")
