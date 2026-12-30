import os
from flask import abort
from pathlib import Path
from datetime import timedelta
from flask import Flask, jsonify
from dotenv import load_dotenv
from web.services.session_service import (
    validate_session_activity
)
from web.services.navigation_service import (
    get_current_user_navigation
)
from web.extensions import (
    db,
    login_manager,
    csrf,
    limiter
)
from flask import render_template, flash, request
from web.services.restricted_session_service import (
    validate_restricted_session
)

# ==========================================
# PROJECT ROOT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BASE_DIR / ".env")


# ==========================================
# APPLICATION FACTORY
# ==========================================

def create_app(test_config=None):

    app = Flask(__name__)

    # Secret key configuration
    secret_key = os.getenv("SECRET_KEY")

    if not secret_key:
        raise RuntimeError("SECRET_KEY is not configured.")

    app.config["SECRET_KEY"] = secret_key

    # Maximum request size, including multipart overhead.

    app.config["MAX_CONTENT_LENGTH"] = 11 * 1024 * 1024

    # ==========================================
    # DATABASE CONFIGURATION
    # ==========================================

    database_path = BASE_DIR / "database" / "users.db"

    app.config["SQLALCHEMY_DATABASE_URI"] = (
        f"sqlite:///{database_path.as_posix()}"
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # ==========================================
    # SESSION CONFIGURATION
    # ==========================================

    # ==========================================
# SESSION SECURITY CONFIGURATION
# ==========================================

    app.config.update(

        SESSION_COOKIE_NAME="predictx_session",

        SESSION_COOKIE_HTTPONLY=True,

        SESSION_COOKIE_SAMESITE="Lax",

        SESSION_COOKIE_SECURE=False,

        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),

        SESSION_REFRESH_EACH_REQUEST=False,

        REMEMBER_COOKIE_HTTPONLY=True,

        REMEMBER_COOKIE_SAMESITE="Lax",

        REMEMBER_COOKIE_SECURE=False,

        WTF_CSRF_TIME_LIMIT=3600,

        SESSION_IDLE_TIMEOUT=timedelta(minutes=30),

        SESSION_ABSOLUTE_TIMEOUT=timedelta(hours=8),

        RESTRICTED_SESSION_TIMEOUT=timedelta(minutes=10),

)

    # ==========================================
    # INITIALIZE EXTENSIONS
    # ==========================================

    # Override configuration for isolated testing
    if test_config is not None:
        app.config.update(test_config)    

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    # ==========================================
    # AUTHENTICATION CONFIGURATION
    # ==========================================

    from web.models import User

    login_manager.login_view = "auth.login"
    login_manager.session_protection = "strong"
    login_manager.login_message = "Please log in to continue."
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id):

        try:
            user = db.session.get(User, int(user_id))

        except (ValueError, TypeError):
            return None

        if user is None or not user.is_active:
            return None

        return user

# ==========================================
# REGISTER BLUEPRINTS
# ==========================================

    from web.routes.api import api_bp
    from web.routes.auth import auth_bp
    from web.routes.dashboard import dashboard_bp
    from web.routes.admin import admin_bp
    from web.routes.datasets import datasets_bp
    from web.routes.monitoring import monitoring_bp

    app.register_blueprint(api_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(datasets_bp)
    app.register_blueprint(monitoring_bp)
    # ==========================================
    # HEALTH CHECK
    # ==========================================

    @app.get("/health")
    def health_check():

        return jsonify({
            "project": "PredictX",
            "version": "2.0",
            "status": "running",
            "framework": "Flask"
        })
    
    app.before_request(validate_session_activity)
    app.before_request(validate_restricted_session)

    # Return the Flask application
    # ==========================================
# RATE LIMIT ERROR HANDLER
# ==========================================

    @app.errorhandler(429)
    def handle_rate_limit(error):

        if request.endpoint == "auth.login":

            flash(
                "Too many login attempts. "
                "Please wait a minute before trying again.",
                "warning"
            )

            return render_template(
                "auth/login.html"
            ), 429

        return jsonify({
            "success": False,
            "error": "RATE_LIMIT_EXCEEDED",
            "message": "Too many requests. Try again later."
        }), 429
    @app.errorhandler(403)
    def handle_forbidden(error):

        if request.path.startswith("/api/"):

            return jsonify({
                "success": False,
                "error": "ACCESS_DENIED",
                "message": (
                    "You do not have permission "
                    "to perform this action."
                )
            }), 403

        return render_template(
            "errors/403.html"
        ), 403
    
    
    # ==========================================
    # GLOBAL TEMPLATE CONTEXT
    # ==========================================

    @app.context_processor
    def inject_navigation():

        return {
            "navigation_groups": get_current_user_navigation()
        }

        # ==========================================
    # ACTIVITY LOG CONFIGURATION
    # ==========================================

    from web.models.audit_log import AuditLog

    from web.services.audit_service import (
        capture_audit_actor,
        record_audit_activity
    )

    with app.app_context():

        AuditLog.__table__.create(
            bind=db.engine,
            checkfirst=True
        )

    app.before_request(capture_audit_actor)

    app.after_request(record_audit_activity)
    
    # ==========================================
    # RETURN FLASK APPLICATION
    # ==========================================

    return app
