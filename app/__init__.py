import logging

from flask import Flask, jsonify, render_template

from . import api, repo, service, views
from .config import Config, finalize


def create_app(overrides=None, start_background=True):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(overrides or {})
    finalize(app.config)
    logging.basicConfig(level=logging.INFO)
    if app.config["BEHIND_PROXY"]:
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.register_blueprint(api.bp)
    app.register_blueprint(views.bp)
    app.teardown_appcontext(repo.close_db)

    @app.context_processor
    def inject():
        try:
            tps = repo.topics()
        except Exception:
            tps = []
        return {"site_title": app.config["SITE_TITLE"], "site_tagline": app.config["SITE_TAGLINE"], "topics": tps}

    @app.after_request
    def headers(r):
        r.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data: https:; style-src 'self'; "
                                                "script-src 'self'; frame-ancestors 'none'; base-uri 'self'")
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "no-referrer"
        return r

    @app.get("/healthz")
    def healthz():
        return jsonify({"status": "ok", **service.state})

    @app.errorhandler(404)
    def nf(_e):
        return render_template("404.html"), 404

    service.refresh(app.config)
    if start_background:
        service.start_periodic(app.config)
    return app
