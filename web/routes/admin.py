
from flask import Blueprint, jsonify, request
from flask_login import current_user
from werkzeug.exceptions import BadRequest

from web.extensions import db

from web.services.authorization_service import (
    permission_required
)

from web.services.user_management_service import (
    UserManagementError,
    UserNotFoundError,
    DuplicateUserError,
    AccountSecurityError,
    get_users,
    get_user_statistics,
    get_user_by_id,
    serialize_user,
    create_user,
    update_user,
    disable_user,
    enable_user,
    reset_user_password,
    revoke_user_sessions
)


# ==========================================
# ADMIN BLUEPRINT
# ==========================================

admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/api/admin"
)


# ==========================================
# STANDARD API RESPONSES
# ==========================================

def success_response(data=None, message=None, status=200):

    payload = {
        "success": True
    }

    if data is not None:
        payload["data"] = data

    if message is not None:
        payload["message"] = message

    return jsonify(payload), status


def error_response(message, error_code, status=400):

    return jsonify({
        "success": False,
        "error": error_code,
        "message": message
    }), status


# ==========================================
# PREVENT RESPONSE CACHING
# ==========================================

@admin_bp.after_request
def prevent_caching(response):

    response.headers["Cache-Control"] = (
        "no-store, private"
    )

    return response


# ==========================================
# JSON REQUEST VALIDATION
# ==========================================

def get_json_payload(allowed_fields):

    if not request.is_json:
        raise UserManagementError(
            "Request must contain JSON data."
        )

    try:
        payload = request.get_json()

    except BadRequest:
        raise UserManagementError(
            "Invalid JSON request."
        ) from None

    if not isinstance(payload, dict):
        raise UserManagementError(
            "Request data must be a JSON object."
        )

    unknown_fields = set(payload) - set(allowed_fields)

    if unknown_fields:
        raise UserManagementError(
            "Request contains unsupported fields."
        )

    return payload


# ==========================================
# ERROR HANDLING
# ==========================================

@admin_bp.errorhandler(UserNotFoundError)
def handle_user_not_found(error):

    db.session.rollback()

    return error_response(
        str(error),
        "USER_NOT_FOUND",
        404
    )


@admin_bp.errorhandler(DuplicateUserError)
def handle_duplicate_user(error):

    db.session.rollback()

    return error_response(
        str(error),
        "DUPLICATE_USER",
        409
    )


@admin_bp.errorhandler(AccountSecurityError)
def handle_account_security(error):

    db.session.rollback()

    return error_response(
        str(error),
        "ACCOUNT_SECURITY_ERROR",
        409
    )


@admin_bp.errorhandler(UserManagementError)
def handle_validation_error(error):

    db.session.rollback()

    return error_response(
        str(error),
        "VALIDATION_ERROR",
        400
    )


# ==========================================
# GET ALL USERS
# ==========================================

@admin_bp.get("/users")
@permission_required("users.view")
def list_users():

    try:
        page = int(request.args.get("page", "1"))

        per_page = int(
            request.args.get("per_page", "10")
        )

    except ValueError:
        raise UserManagementError(
            "Page and page size must be integers."
        ) from None

    if page > 1000000:
        raise UserManagementError(
            "Requested page is too large."
        )

    result = get_users(
        search=request.args.get("search", ""),
        role=request.args.get("role") or None,
        status=request.args.get("status") or None,
        page=page,
        per_page=per_page
    )

    return success_response(data=result)


# ==========================================
# GET USER STATISTICS
# ==========================================

@admin_bp.get("/users/statistics")
@permission_required("users.view")
def user_statistics():

    return success_response(
        data=get_user_statistics()
    )


# ==========================================
# GET INDIVIDUAL USER
# ==========================================

@admin_bp.get("/users/<int:user_id>")
@permission_required("users.view")
def user_details(user_id):

    user = get_user_by_id(user_id)

    return success_response(
        data=serialize_user(user)
    )


# ==========================================
# CREATE USER ACCOUNT
# ==========================================

@admin_bp.post("/users")
@permission_required("users.create")
def create_user_account():

    payload = get_json_payload({
        "full_name",
        "username",
        "email",
        "role"
    })

    result = create_user(
        full_name=payload.get("full_name"),
        username=payload.get("username"),
        email=payload.get("email"),
        role=payload.get("role", "worker")
    )

    return success_response(
        data=result,
        message="User account created successfully.",
        status=201
    )


# ==========================================
# UPDATE USER ACCOUNT
# ==========================================

@admin_bp.patch("/users/<int:user_id>")
@permission_required("users.update")
def update_user_account(user_id):

    payload = get_json_payload({
        "full_name",
        "email",
        "role"
    })

    if not payload:
        raise UserManagementError(
            "Provide at least one field to update."
        )

    user = get_user_by_id(user_id)

    result = update_user(
        actor_id=current_user.id,
        user_id=user_id,
        full_name=payload.get(
            "full_name", user.full_name
        ),
        email=payload.get(
            "email", user.email
        ),
        role=payload.get(
            "role", user.role
        )
    )

    return success_response(
        data=result,
        message="User account updated successfully."
    )


# ==========================================
# DISABLE USER ACCOUNT
# ==========================================

@admin_bp.post("/users/<int:user_id>/disable")
@permission_required("users.disable")
def disable_user_account(user_id):

    result = disable_user(
        actor_id=current_user.id,
        user_id=user_id
    )

    return success_response(
        data=result,
        message="User account disabled successfully."
    )


# ==========================================
# ENABLE USER ACCOUNT
# ==========================================

@admin_bp.post("/users/<int:user_id>/enable")
@permission_required("users.enable")
def enable_user_account(user_id):

    result = enable_user(
        actor_id=current_user.id,
        user_id=user_id
    )

    return success_response(
        data=result,
        message="User account enabled successfully."
    )


# ==========================================
# RESET USER PASSWORD
# ==========================================

@admin_bp.post("/users/<int:user_id>/reset-password")
@permission_required("users.reset_password")
def reset_password(user_id):

    result = reset_user_password(
        actor_id=current_user.id,
        user_id=user_id
    )

    return success_response(
        data=result,
        message="Temporary password generated successfully."
    )


# ==========================================
# REVOKE USER SESSIONS
# ==========================================

@admin_bp.post("/users/<int:user_id>/revoke-sessions")
@permission_required("users.revoke_sessions")
def revoke_sessions(user_id):

    result = revoke_user_sessions(
        actor_id=current_user.id,
        user_id=user_id
    )

    return success_response(
        data=result,
        message="User sessions revoked successfully."
    )
