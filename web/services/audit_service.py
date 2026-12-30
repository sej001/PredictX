from datetime import datetime, timezone

from flask import g, request, current_app
from flask_login import current_user

from web.extensions import db
from web.models.audit_log import AuditLog


# ==========================================
# TRACKED ACTIONS
# ==========================================

AUDIT_ACTIONS = {

    "auth.login": "Login request",
    "auth.logout": "Logout request",
    "auth.change_password": "Password change request",

    "admin.create_user_account": "Create user",
    "admin.update_user_account": "Update user",
    "admin.disable_user_account": "Disable user",
    "admin.enable_user_account": "Enable user",
    "admin.reset_password": "Reset password",
    "admin.revoke_sessions": "Revoke sessions",

    "datasets.upload_dataset": "Upload dataset",
    "datasets.activate_dataset": "Activate dataset",
    "datasets.remove_dataset": "Delete dataset",

    "api.assistant_ask": "AI assistant request",

    "dashboard.update_personal_profile": "Update personal profile",
    "dashboard.change_personal_password": "Change personal password"
}


# ==========================================
# IDENTIFY TRACKED REQUESTS
# ==========================================

def get_audit_action():

    endpoint = request.endpoint or ""

    if request.method not in (
        "POST", "PUT", "PATCH", "DELETE"
    ):
        return None

    if endpoint in AUDIT_ACTIONS:
        return AUDIT_ACTIONS[endpoint]

    if endpoint.startswith("monitoring."):

        return (
            "Monitoring: " +
            endpoint.split(".")[-1]
            .replace("_", " ")
            .capitalize()
        )

    return None


# ==========================================
# CURRENT ACCOUNT SNAPSHOT
# ==========================================

def get_actor():

    if current_user.is_authenticated:

        return {
            "actor_id": current_user.id,
            "username": current_user.username,
            "role": current_user.role
        }

    return {
        "actor_id": None,
        "username": "Guest",
        "role": "guest"
    }


# ==========================================
# RECORD REQUEST ACTOR
# ==========================================

def capture_audit_actor():

    if get_audit_action():
        g.audit_actor = get_actor()


# ==========================================
# SAVE ACTIVITY LOG
# ==========================================

def record_audit_activity(response):

    action = get_audit_action()

    if not action and response.status_code == 403:
        action = "Access denied"

    if not action:
        return response

    try:

        actor = getattr(g, "audit_actor", None)

        if request.endpoint == "auth.login":
            if current_user.is_authenticated:
                actor = get_actor()

        if actor is None:
            actor = get_actor()

        view_args = request.view_args or {}

        target = None

        if "user_id" in view_args:
            target = f"User #{view_args['user_id']}"

        elif "dataset_id" in view_args:
            target = str(view_args["dataset_id"])[:100]

        # Independent transaction for the activity log.

        with db.engine.begin() as connection:

            connection.execute(
                AuditLog.__table__.insert().values(

                    **actor,

                    action=action,

                    target=target,

                    status_code=response.status_code,

                    created_at=datetime.now(timezone.utc)

                )
            )

    except Exception:

        current_app.logger.exception(
            "Unable to save activity log."
        )

    return response


# ==========================================
# RETRIEVE ACTIVITY LOGS
# ==========================================

def get_activity_logs(page=1, status="all"):

    statement = db.select(AuditLog)

    status_ranges = {
        "completed": (200, 299),
        "redirected": (300, 399),
        "rejected": (400, 499),
        "error": (500, 599)
    }

    if status in status_ranges:

        minimum, maximum = status_ranges[status]

        statement = statement.where(
            AuditLog.status_code.between(
                minimum,
                maximum
            )
        )

    statement = statement.order_by(
        AuditLog.created_at.desc(),
        AuditLog.id.desc()
    )

    return db.paginate(
        statement,
        page=max(1, page),
        per_page=15,
        error_out=False
    )