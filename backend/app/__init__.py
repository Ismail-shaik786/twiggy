"""Twiggy Commerce API Flask Application Factory."""

from __future__ import annotations

import logging
import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from app.auth.security import apply_rate_limit
from app.config import CONFIG_MAP
from app.extensions import cors, db, jwt, migrate
from app.models.user import RevokedToken
from app.services.delivery_service import ServiceError
from app.simulator.order_simulator import OrderLifecycleSimulator

logger = logging.getLogger(__name__)


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    env_name = (config_name or os.getenv("FLASK_ENV", "development")).lower()
    cfg_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__)
    cfg = cfg_cls() if env_name == "production" else cfg_cls
    app.config.from_object(cfg)
    if config_overrides:
        app.config.update(config_overrides)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )

    # Ensure models are imported for SQLAlchemy & Alembic metadata
    import importlib
    with app.app_context():
        importlib.import_module("app.models")

    # JWT callbacks (revocation check + clean JSON errors)
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload) -> bool:
        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return db.session.query(RevokedToken.id).filter_by(jti=jti).first() is not None

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "Token has expired.", "code": "TOKEN_EXPIRED"}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(error_string):
        return jsonify({"error": "Invalid authentication token.", "code": "TOKEN_INVALID"}), 401

    @jwt.unauthorized_loader
    def missing_token_callback(error_string):
        return jsonify({"error": "Authorization Bearer token is required.", "code": "TOKEN_MISSING"}), 401

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "Token has been revoked.", "code": "TOKEN_REVOKED"}), 401

    # Global rate limit & security headers
    @app.before_request
    def _global_rate_limit():
        if request.method == "OPTIONS" or request.path in ("/health", "/api/health"):
            return None
        allowed, retry = apply_rate_limit(bucket="api", limit_key="RATE_LIMIT_REQUESTS_PER_MINUTE")
        if not allowed:
            return (
                jsonify({"error": "Rate limit exceeded.", "code": "RATE_LIMITED"}),
                429,
                {"Retry-After": str(retry)},
            )
        return None

    @app.after_request
    def _add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Consistent JSON error handlers
    @app.errorhandler(ServiceError)
    def handle_service_error(err: ServiceError):
        payload = {"error": err.message, "code": err.code}
        if err.details:
            payload["details"] = err.details
        return jsonify(payload), err.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(err: HTTPException):
        return jsonify({"error": err.description, "code": err.name.upper().replace(" ", "_")}), err.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        db.session.rollback()
        logger.exception("Unhandled server exception")
        return jsonify({"error": "An internal server error occurred.", "code": "INTERNAL_ERROR"}), 500

    # Register blueprints
    from app.routes.auth_routes import auth_bp
    from app.routes.cart_routes import cart_bp
    from app.routes.conversation_routes import conversation_bp
    from app.routes.evaluation_routes import evaluation_bp
    from app.routes.health_routes import health_bp
    from app.routes.menu_routes import menu_bp
    from app.routes.order_routes import order_bp
    from app.routes.profile_routes import profile_bp
    from app.routes.restaurant_routes import restaurant_bp

    for bp in (
        health_bp,
        auth_bp,
        profile_bp,
        restaurant_bp,
        menu_bp,
        cart_bp,
        order_bp,
        conversation_bp,
        evaluation_bp,
    ):
        app.register_blueprint(bp)

    # Start background order simulator if enabled (skip Flask debug reloader parent)
    if app.config.get("SIMULATOR_ENABLED") and not app.config.get("TESTING"):
        is_reloader_parent = app.debug and os.environ.get("WERKZEUG_RUN_MAIN") not in ("true", None)
        if not is_reloader_parent:
            simulator = OrderLifecycleSimulator(app)
            simulator.start()
            app.extensions["order_simulator"] = simulator

    return app
