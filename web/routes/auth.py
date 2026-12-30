from flask import current_app

from web.services.database_service import (
    load_machine_history,
    serialize_readings
)
from datetime import datetime, timezone

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    make_response
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user
)

from web.extensions import db, limiter

from web.services.auth_service import (
    authenticate_user
)

from web.services.session_service import (
    initialize_user_session
)

from web.services.rate_limit_service import (
    login_ip_key,
    login_username_key,
    deduct_failed_login,
    password_change_ip_key,
    password_change_user_key
)

from web.services.authorization_service import (
    permission_required
)

from web.services.restricted_session_service import (
    initialize_restricted_session,
    get_restricted_user,
    RestrictedSessionError
)

from web.services.password_service import (
    change_temporary_password,
    PasswordChangeError
)


# ==========================================
# AUTHENTICATION BLUEPRINT
# ==========================================

auth_bp = Blueprint("auth", __name__)


# ==========================================
# PASSWORD CHANGE PAGE RESPONSE
# ==========================================

def render_password_change_page(status_code=200):

    response = make_response(
        render_template("auth/change_password.html"),
        status_code
    )

    response.headers["Cache-Control"] = (
        "no-store, private"
    )

    return response


# ==========================================
# LOGIN
# ==========================================

@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit(
    "5 per minute",
    key_func=login_ip_key,
    methods=["POST"],
    deduct_when=deduct_failed_login
)
@limiter.limit(
    "5 per minute",
    key_func=login_username_key,
    methods=["POST"],
    deduct_when=deduct_failed_login
)
def login():

    if current_user.is_authenticated:

        return redirect(
            url_for("auth.dashboard")
        )

    if get_restricted_user() is not None:

        return redirect(
            url_for("auth.change_password")
        )

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        )

        password = request.form.get(
            "password", ""
        )

        user = authenticate_user(
            username,
            password
        )

        if user is None:

            flash(
                "Invalid username or password.",
                "danger"
            )

            return render_template(
                "auth/login.html"
            ), 401

        # ==================================
        # TEMPORARY PASSWORD AUTHENTICATION
        # ==================================

        if user.must_change_password:

            if user.is_temporary_password_expired():

                flash(
                    "Temporary password has expired. "
                    "Contact your administrator.",
                    "warning"
                )

                return render_template(
                    "auth/login.html"
                ), 403

            try:

                initialize_restricted_session(user)

            except RestrictedSessionError:

                session.clear()

                flash(
                    "Unable to initialize password "
                    "change session. Please try again.",
                    "warning"
                )

                return render_template(
                    "auth/login.html"
                ), 403

            return redirect(
                url_for("auth.change_password")
            )

        # ==================================
        # NORMAL AUTHENTICATION
        # ==================================

        user.last_login = datetime.now(
            timezone.utc
        )

        db.session.commit()

        session.clear()

        login_user(
            user,
            remember=False,
            fresh=True
        )

        initialize_user_session()

        flash(
            "Login successful!",
            "success"
        )

        return redirect(
            url_for("auth.dashboard")
        )

    return render_template("auth/login.html")


# ==========================================
# MANDATORY PASSWORD CHANGE
# ==========================================

@auth_bp.route(
    "/change-password",
    methods=["GET", "POST"]
)
@limiter.limit(
    "10 per minute",
    key_func=password_change_ip_key,
    methods=["POST"]
)
@limiter.limit(
    "5 per minute",
    key_func=password_change_user_key,
    methods=["POST"]
)
def change_password():

    if current_user.is_authenticated:

        return redirect(
            url_for("auth.dashboard")
        )

    user = get_restricted_user()

    if user is None:

        session.clear()

        flash(
            "Please log in to continue.",
            "warning"
        )

        return redirect(
            url_for("auth.login")
        )

    if request.method == "POST":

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

            change_temporary_password(
                user.id,
                current_password,
                new_password,
                confirm_password
            )

        except PasswordChangeError as error:

            flash(
                str(error),
                "danger"
            )

            return render_password_change_page(
                status_code=400
            )

        # Never promote a restricted session
        # directly into a normal login session.

        session.clear()

        flash(
            "Password changed successfully. "
            "Please log in using your new password.",
            "success"
        )

        return redirect(
            url_for("auth.login")
        )

    return render_password_change_page()


# ==========================================
# CANCEL PASSWORD CHANGE
# ==========================================

@auth_bp.post("/cancel-password-change")
def cancel_password_change():

    if current_user.is_authenticated:

        return redirect(
            url_for("auth.dashboard")
        )

    session.clear()

    flash(
        "Password change cancelled. "
        "Please log in again.",
        "info"
    )

    return redirect(
        url_for("auth.login")
    )


# ==========================================
# NORMAL LOGOUT
# ==========================================

@auth_bp.post("/logout")
@login_required
def logout():

    logout_user()

    session.clear()

    flash(
        "You have been logged out successfully.",
        "success"
    )

    return redirect(
        url_for("auth.login")
    )


# ==========================================
# DASHBOARD
# ==========================================

@auth_bp.get("/dashboard")
@permission_required("dashboard.view")
def dashboard():

    summary = None
    latest = None
    recent_readings = []
    error = None

    try:

        history = load_machine_history("MACHINE-001")

        failure_mask = history["failure_prediction"] == 1
        anomaly_mask = history["anomaly_detected"] == 1

        summary = {
            "total": len(history),
            "flagged": int((failure_mask | anomaly_mask).sum()),
            "failures": int(failure_mask.sum()),
            "anomalies": int(anomaly_mask.sum())
        }

        recent_readings = serialize_readings(
            history.tail(5)
        )[::-1]

        if recent_readings:
            latest = recent_readings[0]

    except Exception:

        current_app.logger.exception(
            "Unable to load dashboard overview."
        )

        error = "Machine monitoring data is currently unavailable."

    return render_template(
        "dashboard/test_dashboard.html",
        page_title="Overview",
        summary=summary,
        latest=latest,
        recent_readings=recent_readings,
        error=error
    )
