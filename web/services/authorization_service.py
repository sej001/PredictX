
from functools import wraps

from flask import abort, jsonify, request

from flask_login import current_user

from web.extensions import login_manager

from config.permissions import (
    has_permission,
    get_role_permissions
)


# ==========================================
# CURRENT USER PERMISSIONS
# ==========================================

def get_current_user_permissions():

    if not current_user.is_authenticated:
        return frozenset()

    if not current_user.is_active:
        return frozenset()

    if current_user.must_change_password:
        return frozenset()

    return get_role_permissions(
        current_user.role
    )


def current_user_has_permission(permission):

    if not isinstance(permission, str):
        return False

    return (
        permission in get_current_user_permissions()
    )


# ==========================================
# UNAUTHORIZED RESPONSE
# ==========================================

def unauthorized_response():

    if request.path.startswith("/api/"):

        return jsonify({
            "success": False,
            "error": "AUTHENTICATION_REQUIRED",
            "message": "Please log in to continue."
        }), 401

    return login_manager.unauthorized()


# ==========================================
# FORBIDDEN RESPONSE
# ==========================================

def forbidden_response():

    if request.path.startswith("/api/"):

        return jsonify({
            "success": False,
            "error": "ACCESS_DENIED",
            "message": (
                "You do not have permission "
                "to perform this action."
            )
        }), 403

    abort(403)


# ==========================================
# PERMISSION REQUIRED DECORATOR
# ==========================================

def permission_required(permission):

    def decorator(view_function):

        @wraps(view_function)
        def wrapped_view(*args, **kwargs):

            if not current_user.is_authenticated:

                return unauthorized_response()

            if not current_user_has_permission(
                permission
            ):

                return forbidden_response()

            return view_function(
                *args,
                **kwargs
            )

        return wrapped_view

    return decorator


# ==========================================
# ADMINISTRATOR REQUIRED DECORATOR
# ==========================================

def admin_required(view_function):

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        if not current_user.is_authenticated:

            return unauthorized_response()

        if (
            not current_user.is_active
            or current_user.must_change_password
            or current_user.role != "admin"
        ):

            return forbidden_response()

        return view_function(
            *args,
            **kwargs
        )

    return wrapped_view
