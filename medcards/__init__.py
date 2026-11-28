"""MedCards application factory."""
import os
import secrets
from datetime import timedelta

from flask import Flask, jsonify, render_template
from sqlalchemy import text

from .extensions import db


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    secret = os.environ.get("SECRET_KEY")
    if not secret:
        secret = secrets.token_hex(32)
        app.logger.warning("SECRET_KEY not set; using a temporary key (sessions reset on restart).")

    db_url = os.environ.get("DATABASE_URL") or "sqlite:///" + os.path.join(app.instance_path, "medcards.db")
    on_render = bool(os.environ.get("RENDER"))
    app.config.update(
        SECRET_KEY=secret,
        SQLALCHEMY_DATABASE_URI=db_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=on_render or os.environ.get("COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        MAX_CONTENT_LENGTH=64 * 1024,
        NEW_CARDS_PER_DAY=20,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    from .models import Term  # noqa: F401  (register tables)
    from . import seed
    from .api import bp as api_bp, build_index

    with app.app_context():
        try:
            db.create_all()
            seed.sync_terms()
        except Exception as exc:  # another worker may be seeding at the same time
            db.session.rollback()
            app.logger.warning("Seed skipped: %s", exc)
        build_index(app)

    app.register_blueprint(api_bp)

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="ok", terms=len(app.extensions["term_index"]))
        except Exception:
            return jsonify(status="error"), 503

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
        )
        if resp.mimetype == "application/json":
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(404)
    def not_found(_e):
        from flask import request
        if request.path.startswith("/api/"):
            return jsonify(error="Not found."), 404
        return "Page not found. Go back to the <a href='/'>MedCards home page</a>.", 404

    @app.errorhandler(413)
    def too_large(_e):
        return jsonify(error="Request too large."), 413

    return app
