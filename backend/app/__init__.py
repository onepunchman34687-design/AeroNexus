"""AeroNexus Flask application factory."""

from flask import Flask, jsonify
from flask_cors import CORS
from flask_migrate import Migrate
from werkzeug.exceptions import HTTPException

from config import Config
from app.models import db

# `flask db ...` (Alembic) works against the same metadata as the app, so a
# managed Postgres database can be brought to the current schema with
# `FLASK_APP=wsgi flask db upgrade`.
migrate = Migrate()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.json.sort_keys = False

    db.init_app(app)
    migrate.init_app(app, db)

    # Only the Vite dev server may call this API from a browser.
    CORS(app, origins=app.config["CORS_ORIGINS"])

    from app.routes.agents import agents_bp
    from app.routes.cascade import cascade_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.disruptions import disruptions_bp
    from app.routes.flights import flights_bp
    from app.routes.network import network_bp
    from app.routes.ops import ops_bp
    from app.routes.resources import resources_bp
    from app.routes.turnaround import turnaround_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(flights_bp)
    app.register_blueprint(disruptions_bp)
    app.register_blueprint(agents_bp)
    app.register_blueprint(cascade_bp)
    app.register_blueprint(ops_bp)
    app.register_blueprint(network_bp)
    app.register_blueprint(resources_bp)
    app.register_blueprint(turnaround_bp)

    @app.get("/api/health")
    def health():
        return jsonify(
            {
                "success": True,
                "data": {
                    "status": "ok",
                    "service": "AeroNexus API",
                    "simulated_data": True,
                },
            }
        )

    # -- Standardized error responses (never leak stack traces) -------------
    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return (
            jsonify(
                {
                    "success": False,
                    "error": error.description,
                    "code": (error.name or "HTTP_ERROR").upper().replace(" ", "_"),
                }
            ),
            error.code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled error: %s", error)
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Something went wrong on the server. Please try again.",
                    "code": "INTERNAL_SERVER_ERROR",
                }
            ),
            500,
        )

    return app
