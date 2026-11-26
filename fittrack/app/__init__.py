import pymysql
from flask import Flask, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

from . import auth, db
from .config import Config
from .utils import ApiError, AppJSONProvider


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    app.json = AppJSONProvider(app)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    app.before_request(auth.load_user)
    app.before_request(auth.check_csrf)

    @app.context_processor
    def inject_globals():
        from flask import g

        return {"csrf_token": auth.csrf_token, "current_user": getattr(g, "user", None)}

    from .routes import auth_api, checkin, dashboard, exercises, nutrition, pages, records

    for module in (pages, auth_api, dashboard, exercises, records, nutrition, checkin):
        app.register_blueprint(module.bp)

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=(self)")
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(ApiError)
    def handle_api_error(err):
        return jsonify(error=err.message), err.status

    @app.errorhandler(pymysql.err.MySQLError)
    def handle_db_error(err):
        app.logger.exception("Database error: %s", err)
        return jsonify(error="The database is unavailable right now. Please try again."), 503

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return jsonify(error="Not found."), 404
        from flask import render_template

        return render_template("error.html", code=404, message="That page doesn't exist."), 404

    @app.errorhandler(413)
    def too_large(err):
        return jsonify(error="Request is too large."), 413

    from . import cli

    cli.register(app)
    return app
