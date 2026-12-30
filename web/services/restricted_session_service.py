
import time

from flask import (
    current_app,
    session,
    request,
    redirect,
    url_for,
    flash,
    jsonify
)

from flask_login import current_user

from web.extensions import db
from web.models import User

from web.services.session_service import (
    is_valid_timestamp
)


# ==========================================
# RESTRICTED SESSION CONFIGURATION
# ==========================================

RESTRICTED_SESSION_KEY = "restricted_auth"

ALLOWED_ENDPOINTS = frozenset({
    "static",
    "health_check",
    "auth.login",
    "auth.change_password",
    "auth.cancel_password_change",
})


class RestrictedSessionError(ValueError):
    pass


# ==========================================
# INITIALIZE RESTRICTED SESSION
# ==========================================

def initialize_restricted_session(user):

    if current_user.is_authenticated:
        raise RestrictedSessionError(
            "A normal login session already exists."
        )

    if not user.account_active:
        raise RestrictedSessionError(
            "Account is unavailable."
        )

    if not user.must_change_password:
        raise RestrictedSessionError(
            "Password change is not required."
        )

    if user.is_temporary_password_expired():
        raise RestrictedSessionError(
            "Temporary password has expired."
        )

    session.clear()

    session[RESTRICTED_SESSION_KEY] = {
        "user_id": user.id,
        "session_version": user.session_version,
        "created_at": time.time(),
    }

    session.permanent = False


# ==========================================
# CHECK RESTRICTED SESSION
# ==========================================

def has_restricted_session():

    return RESTRICTED_SESSION_KEY in session


# ==========================================
# CLEAR RESTRICTED SESSION
# ==========================================

def clear_restricted_session():

    session.pop(
        RESTRICTED_SESSION_KEY,
        None
    )


# ==========================================
# GET RESTRICTED USER
# ==========================================

def get_restricted_user():

    if current_user.is_authenticated:
        return None

    restricted = session.get(
        RESTRICTED_SESSION_KEY
    )

    if not isinstance(restricted, dict):
        return None

    user_id = restricted.get("user_id")

    stored_version = restricted.get(
        "session_version"
    )

    created_at = restricted.get(
        "created_at"
    )

    if type(user_id) is not int or user_id < 1:
        return None

    if type(stored_version) is not int:
        return None

    if not is_valid_timestamp(created_at):
        return None

    current_time = time.time()

    if created_at > current_time:
        return None

    maximum_lifetime = current_app.config[
        "RESTRICTED_SESSION_TIMEOUT"
    ].total_seconds()

    if current_time - created_at >= maximum_lifetime:
        return None

    user = db.session.get(User, user_id)

    if user is None:
        return None

    if not user.account_active:
        return None

    if not user.must_change_password:
        return None

    if user.session_version != stored_version:
        return None

    if user.is_temporary_password_expired():
        return None

    return user


# ==========================================
# VALIDATE RESTRICTED REQUEST
# ==========================================

def validate_restricted_session():

    if request.endpoint == "static":
        return None

    if not has_restricted_session():
        return None

    user = get_restricted_user()

    if user is None:

        clear_restricted_session()

        if request.path.startswith("/api/"):

            return jsonify({
                "success": False,
                "error": "RESTRICTED_SESSION_EXPIRED",
                "message": "Please log in again."
            }), 401

        flash(
            "Your password change session has expired. "
            "Please log in again.",
            "warning"
        )

        return redirect(
            url_for("auth.login")
        )

    if request.endpoint in ALLOWED_ENDPOINTS:
        return None

    if request.path.startswith("/api/"):

        return jsonify({
            "success": False,
            "error": "PASSWORD_CHANGE_REQUIRED",
            "message": (
                "Change your temporary password "
                "before accessing this resource."
            )
        }), 403

    # The actual password change route will
    # be registered in the next development step.
    if "auth.change_password" in current_app.view_functions:

        return redirect(
            url_for("auth.change_password")
        )

    return redirect(
        url_for("auth.login")
    )
