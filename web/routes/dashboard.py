from web.services.audit_service import (
    get_activity_logs
)
from web.services.authorization_service import (
    permission_required
)
from web.services.database_service import get_recent_readings

from src.assistant.context_engine import (
    get_shap_explanation_context,
    get_global_shap_context,
    get_recent_alert_context
)
from flask import (
    Blueprint,
    current_app,
    render_template,
    request,
    flash,
    redirect,
    url_for,
    session
)

from flask_login import current_user, logout_user

from web.extensions import db, limiter
from web.models import User

from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError

from web.services.localization_service import (
    LANGUAGES, normalize_language, translate
)

from web.services.user_management_service import (
    validate_full_name,
    validate_email,
    check_duplicate_user,
    commit_user_changes,
    UserManagementError
)

from web.services.password_service import (
    validate_new_password,
    PasswordChangeError
)
dashboard_bp = Blueprint(
    "dashboard",
    __name__,
    url_prefix="/dashboard"
)


# ==========================================
# DASHBOARD LANGUAGE CONTEXT (ALL BLUEPRINTS)
# ==========================================

@dashboard_bp.app_context_processor
def inject_localization():
    language = normalize_language(
        getattr(current_user, "language", "en")
    )

    def t(text):
        return translate(text, language)

    return {
        "ui_language": language,
        "supported_languages": LANGUAGES,
        "t": t
    }


# ==========================================
# REUSABLE PLACEHOLDER PAGE
# ==========================================

def render_dashboard_page(title, description, icon):

    return render_template(
        "dashboard/placeholder.html",
        page_title=title,
        page_description=description,
        page_icon=icon
    )


# ==========================================
# WORKSPACE ROUTES
# ==========================================

# ==========================================
# PERSONAL SETTINGS PAGE
# ==========================================

@dashboard_bp.get("/personal-settings")
@permission_required("profile.view")
def personal_settings():

    return render_template(
        "dashboard/personal_settings.html",
        page_title="Personal Settings"
    )


# ==========================================
# UPDATE PERSONAL LANGUAGE
# ==========================================

@dashboard_bp.post("/personal-settings/language")
@permission_required("profile.update")
def update_personal_language():
    language = request.form.get("language", "")

    if language not in LANGUAGES:
        flash("Unsupported language.", "warning")
        return redirect(url_for("dashboard.personal_settings"), code=303)

    try:
        current_user.language = language
        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Unable to save language preference.")
        flash("Unable to save your language preference.", "danger")

    else:
        flash("Language updated successfully.", "success")

    return redirect(url_for("dashboard.personal_settings"), code=303)


# ==========================================
# UPDATE PERSONAL PROFILE
# ==========================================

@dashboard_bp.post("/personal-settings/profile")
@permission_required("profile.update")
def update_personal_profile():

    try:

        full_name = validate_full_name(
            request.form.get("full_name")
        )

        email = validate_email(
            request.form.get("email")
        )

        check_duplicate_user(
            username=current_user.username,
            email=email,
            exclude_user_id=current_user.id
        )

        current_user.full_name = full_name
        current_user.email = email

        commit_user_changes(
            current_user._get_current_object()
        )

        flash(
            "Profile updated successfully.",
            "success"
        )

    except UserManagementError as error:

        db.session.rollback()

        flash(str(error), "danger")

        return render_template(
            "dashboard/personal_settings.html",
            page_title="Personal Settings"
        ), 400

    return redirect(
        url_for("dashboard.personal_settings")
    )


# ==========================================
# CHANGE PERSONAL PASSWORD
# ==========================================

@dashboard_bp.post("/personal-settings/password")
@permission_required("password.change_own")
@limiter.limit("5 per minute")
def change_personal_password():

    current_password = request.form.get(
        "current_password", ""
    )

    new_password = request.form.get(
        "new_password", ""
    )

    confirm_password = request.form.get(
        "confirm_password", ""
    )

    try:

        if not current_user.check_password(
            current_password
        ):
            raise PasswordChangeError(
                "Current password is incorrect."
            )

        new_password = validate_new_password(
            new_password,
            confirm_password
        )

        if current_user.check_password(new_password):

            raise PasswordChangeError(
                "New password must be different."
            )

        original_hash = current_user.password_hash

        original_version = current_user.session_version

        password_holder = User()

        password_holder.set_password(
            new_password
        )

        statement = (

            update(User)

            .where(
                User.id == current_user.id,
                User.account_active.is_(True),
                User.must_change_password.is_(False),
                User.password_hash == original_hash,
                User.session_version == original_version
            )

            .values(
                password_hash=password_holder.password_hash,
                session_version=original_version + 1
            )

            .execution_options(
                synchronize_session=False
            )
        )

        result = db.session.execute(statement)

        if result.rowcount != 1:

            raise PasswordChangeError(
                "Account credentials changed. Please log in again."
            )

        db.session.commit()

    except PasswordChangeError as error:

        db.session.rollback()

        flash(str(error), "danger")

        return render_template(
            "dashboard/personal_settings.html",
            page_title="Personal Settings"
        ), 400

    except Exception:

        db.session.rollback()

        raise

    logout_user()

    session.clear()

    flash(
        "Password changed successfully. Log in again.",
        "success"
    )

    return redirect(
        url_for("auth.login")
    )


@dashboard_bp.get("/live-monitoring")
@permission_required("monitoring.view")
def live_monitoring():

    return render_template(
        "dashboard/live_monitoring.html",
        page_title="Live Monitoring"
    )


@dashboard_bp.get("/control-center")
@permission_required("monitoring.start")
def control_center():

    from web.services.authorization_service import (
        current_user_has_permission
    )

    return render_template(
        "dashboard/control_center.html",
        page_title="Control Center",
        can_configure=current_user_has_permission(
            "monitoring.configure"
        )
    )


@dashboard_bp.get("/alert-center")
@permission_required("alerts.view")
def alert_center():

    alert_context = None
    error = None

    try:

        alert_context = get_recent_alert_context(
            machine_id=None,
            limit=20
        )

    except Exception:

        current_app.logger.exception(
            "Alert Center failed to load."
        )

        error = "Unable to load alert data."

    return render_template(
        "dashboard/alert_center.html",
        page_title="Alert Center",
        alert_context=alert_context,
        error=error
    )

@dashboard_bp.get("/historical-analytics")
@permission_required("analytics.view")
def historical_analytics():

    return render_template(
        "dashboard/historical_analytics.html",
        page_title="Historical Analytics"
    )


@dashboard_bp.get("/ai-explainability")
@permission_required("explainability.view")
def ai_explainability():

    view = request.args.get("view", "local")
    requested = request.args.get("reading_id", "").strip()

    result = None
    error = None
    recent = []
    maximum = 1

    if view not in ("local", "global"):
        view = "local"

    try:

        if view == "global":

            result = get_global_shap_context(
                sample_size=200
            )

        else:

            recent = get_recent_readings(
                machine_id="MACHINE-001",
                limit=50
            )

            reading_id = None

            if requested:

                reading_id = int(requested)

                if not 1 <= reading_id <= 2**63 - 1:
                    raise ValueError("Invalid reading ID.")

            result = get_shap_explanation_context(
                machine_id="MACHINE-001",
                reading_id=reading_id
            )

            maximum = max(
                (
                    item["absolute_impact"] or 0
                    for item in result.get(
                        "feature_contributions", []
                    )
                ),
                default=0
            ) or 1

    except ValueError:

        error = "Invalid reading ID or incompatible reading data."

    except Exception:

        current_app.logger.exception(
            "AI explainability failed."
        )

        error = "Unable to generate SHAP explanation."

    return render_template(
        "dashboard/ai_explainability.html",
        page_title="AI Explainability",
        view=view,
        result=result,
        recent=recent,
        requested=requested,
        maximum=maximum,
        error=error
    )


# ==========================================
# ADMINISTRATION ROUTES
# ==========================================

@dashboard_bp.get("/user-management")
@permission_required("users.view")
def user_management():

    return render_template(
        "dashboard/user_management.html",
        page_title="User Management"
    )


@dashboard_bp.get("/activity-logs")
@permission_required("audit.view")
def activity_logs():

    page = request.args.get(
        "page",
        1,
        type=int
    )

    status = request.args.get(
        "status",
        "all"
    )

    if status not in (
        "all",
        "completed",
        "redirected",
        "rejected",
        "error"
    ):
        status = "all"

    logs = get_activity_logs(
        page=page,
        status=status
    )

    return render_template(
        "dashboard/activity_logs.html",
        page_title="Activity Logs",
        logs=logs,
        status=status
    )

@dashboard_bp.get("/dataset-management")
@permission_required("datasets.view")
def dataset_management():

    return render_template(
        "dashboard/dataset_management.html",
        page_title="Dataset Management"
    )


@dashboard_bp.get("/system-settings")
@permission_required("settings.view")
def system_settings():

    import os

    from src.datasets.dataset_registry import DatasetRegistry
    from src.predictions.predict import threshold
    from src.assistant import llm_client

    config = current_app.config

    dataset = DatasetRegistry().get_active_dataset()

    settings = {
        "dataset": dataset["filename"],
        "total_rows": dataset["row_count"],
        "machine_id": "MACHINE-001",
        "threshold": float(threshold) * 100,
        "gemini_configured": bool(
            os.getenv("GEMINI_API_KEY", "").strip()
        ),
        "gemini_model": getattr(
            llm_client, "MODEL_NAME", "Not specified"
        ),
        "idle_timeout": int(
            config["SESSION_IDLE_TIMEOUT"].total_seconds() / 60
        ),
        "absolute_timeout": int(
            config["SESSION_ABSOLUTE_TIMEOUT"].total_seconds() / 3600
        ),
        "http_only": config["SESSION_COOKIE_HTTPONLY"],
        "same_site": config["SESSION_COOKIE_SAMESITE"],
        "secure_cookie": config["SESSION_COOKIE_SECURE"]
    }

    return render_template(
        "dashboard/system_settings.html",
        page_title="System Settings",
        settings=settings
    )
