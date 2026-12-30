from flask import request
from flask_limiter.util import get_remote_address


# ==========================================
# IP ADDRESS RATE LIMIT KEY
# ==========================================

def login_ip_key():

    return f"login-ip:{get_remote_address()}"


# ==========================================
# USERNAME RATE LIMIT KEY
# ==========================================

def login_username_key():

    username = request.form.get(
        "username", ""
    ).strip().lower()

    return f"login-user:{username[:50]}"


# ==========================================
# COUNT FAILED LOGIN ATTEMPTS
# ==========================================

def deduct_failed_login(response):

    return response.status_code == 401


# ==========================================
# PASSWORD CHANGE RATE LIMIT KEYS
# ==========================================

def password_change_ip_key():

    return f"password-change-ip:{get_remote_address()}"


def password_change_user_key():

    from flask import session

    restricted = session.get("restricted_auth")

    if isinstance(restricted, dict):

        user_id = restricted.get("user_id")

        if type(user_id) is int and user_id > 0:

            return f"password-change-user:{user_id}"

    return f"password-change-unknown:{get_remote_address()}"