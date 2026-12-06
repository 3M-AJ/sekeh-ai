import os
from flask import Flask, jsonify
from flask_cors import CORS
from flasgger import Swagger
from sqlalchemy import text
from config import Config
from .extensions import db, bcrypt, jwt
from .models import TokenBlocklist


def _get_allowed_origins():
    raw = os.getenv("CORS_ORIGINS", "").strip()
    if not raw:
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://0.0.0.0:5173",
            "https://3m-aj.github.io",
            "https://moh3n31.github.io",
            "https://moh3n31.github.io/sekeh_front",
        ]
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


def create_app(config_overrides: dict | None = None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    # Avoid SQLite pool_pre_ping / pool_recycle issues if overridden in tests
    uri = app.config.get("SQLALCHEMY_DATABASE_URI") or ""
    if uri.startswith("sqlite:"):
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {}

    allowed_origins = _get_allowed_origins()

    CORS(
        app,
        resources={r"/api/*": {"origins": allowed_origins}},
        allow_headers=["Content-Type", "Authorization", "Idempotency-Key"],
        expose_headers=["Content-Type", "Content-Disposition"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        max_age=86400,
        supports_credentials=False,
    )

    Swagger(app)

    db.init_app(app)
    bcrypt.init_app(app)
    jwt.init_app(app)

    @app.get("/api/_debug/cors")
    def debug_cors():
        return jsonify(
            {
                "allowed_origins": allowed_origins,
                "env_CORS_ORIGINS": os.getenv("CORS_ORIGINS"),
            }
        )

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return (
            db.session.query(TokenBlocklist.id)
            .filter_by(jti=jti)
            .scalar()
            is not None
        )

    @jwt.unauthorized_loader
    def jwt_missing_token(reason):
        from chat_api.utils.response_utils import api_error_from_key
        return api_error_from_key("auth.missingToken", error=f"missing token: {reason}")

    @jwt.invalid_token_loader
    def jwt_invalid_token(reason):
        from chat_api.utils.response_utils import api_error_from_key
        return api_error_from_key("auth.invalidToken", error=f"invalid token: {reason}")

    @jwt.expired_token_loader
    def jwt_expired_token(jwt_header, jwt_payload):
        from chat_api.utils.response_utils import api_error_from_key
        return api_error_from_key("auth.tokenExpired")

    @jwt.revoked_token_loader
    def jwt_revoked_token(jwt_header, jwt_payload):
        from chat_api.utils.response_utils import api_error_from_key
        return api_error_from_key("auth.tokenRevoked")

    # Register blueprints
    from .routes.auth import auth_bp
    from .routes.chat import chat_bp
    from .routes.message import message_bp
    from .routes.landing import landing_bp
    from .routes.admin import admin_bp
    from .routes.resume import resume_bp
    from .routes.users import users_bp
    from .routes.bookmark import bookmark_bp
    from .routes.jobs import jobs_bp

    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(chat_bp, url_prefix="/api")
    app.register_blueprint(message_bp, url_prefix="/api")
    app.register_blueprint(landing_bp, url_prefix="/api")
    app.register_blueprint(admin_bp, url_prefix="/api")
    app.register_blueprint(resume_bp, url_prefix="/api")
    app.register_blueprint(users_bp, url_prefix="/api")
    app.register_blueprint(bookmark_bp, url_prefix="/api")
    app.register_blueprint(jobs_bp, url_prefix="/api")

    with app.app_context():
        # Remote Postgres can drop connections at boot; retry briefly.
        last_err = None
        for attempt in range(1, 4):
            try:
                if db.engine.dialect.name == "postgresql":
                    with db.engine.connect() as conn:
                        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
                        conn.commit()
                db.create_all()
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                app.logger.warning(
                    "Database init attempt %s/3 failed: %s", attempt, exc
                )
        if last_err is not None:
            raise last_err

    return app
