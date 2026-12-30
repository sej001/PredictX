import time
import math

from flask import (
    current_app,
    session,
    request,
    redirect,
    url_for,
    flash,
    jsonify
)

from flask_login import (
    current_user,
    logout_user
)


# ==========================================
# INITIALIZE USER SESSION
# ==========================================

def initialize_user_session():

    current_time = time.time()

    session["login_time"] = current_time
    session["last_activity"] = current_time

    session["session_version"] = (
        current_user.session_version
    )

    session.permanent = False


# ==========================================
# EXPIRE USER SESSION
# ==========================================

def expire_user_session(message):

    logout_user()
    session.clear()

    if request.path.startswith("/api/"):

        return jsonify({
            "success": False,
            "error": "SESSION_EXPIRED",
            "message": message
        }), 401

    flash(message, "warning")

    return redirect(url_for("auth.login"))


# ==========================================
# VALIDATE SESSION TIMESTAMP
# ==========================================

def is_valid_timestamp(value):

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


# ==========================================
# VALIDATE USER SESSION
# ==========================================

def validate_session_activity():

    if request.endpoint == "static":
        return None

    if not current_user.is_authenticated:
        return None

    

# ======================================
# SESSION VERSION VALIDATION
# ======================================

    stored_version = session.get("session_version")

    if (
        type(stored_version) is not int
        or stored_version != current_user.session_version
    ):

        return expire_user_session(
        "Your session has been revoked. "
        "Please log in again."
    )

    current_time = time.time()

    login_time = session.get("login_time")
    last_activity = session.get("last_activity")

    # Validate session timestamps

    if (
        not is_valid_timestamp(login_time)
        or not is_valid_timestamp(last_activity)
    ):

        return expire_user_session(
            "Your session is invalid. Please log in again."
        )

    if not login_time <= last_activity <= current_time:

        return expire_user_session(
            "Your session is invalid. Please log in again."
        )

    # ======================================
    # ABSOLUTE SESSION TIMEOUT
    # ======================================

    absolute_timeout = current_app.config[
        "SESSION_ABSOLUTE_TIMEOUT"
    ].total_seconds()

    session_age = current_time - login_time

    if session_age >= absolute_timeout:

        return expire_user_session(
            "Your maximum session lifetime has expired. "
            "Please log in again."
        )

    # ======================================
    # INACTIVITY TIMEOUT
    # ======================================

    idle_timeout = current_app.config[
        "SESSION_IDLE_TIMEOUT"
    ].total_seconds()

    elapsed_time = current_time - last_activity

    if elapsed_time >= idle_timeout:

        return expire_user_session(
            "Your session expired due to inactivity. "
            "Please log in again."
        )

    # Automatic monitoring polling is not user activity.

    automatic_poll = (
        request.method == "GET"
        and request.headers.get("X-PredictX-Poll") == "1"
        and request.endpoint in {
            "monitoring.status",
            "monitoring.configuration",
            "api.machine_history"
        }
    )

    if not automatic_poll:

        session["last_activity"] = current_time

    return None