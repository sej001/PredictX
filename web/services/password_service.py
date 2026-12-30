
from datetime import datetime, timezone

from sqlalchemy import update

from web.extensions import db
from web.models import User


# ==========================================
# PASSWORD CHANGE EXCEPTIONS
# ==========================================

class PasswordChangeError(ValueError):
    pass


# ==========================================
# VALIDATE NEW PASSWORD
# ==========================================

def validate_new_password(
    new_password,
    confirm_password
):

    if not isinstance(new_password, str):
        raise PasswordChangeError(
            "New password must be a string."
        )

    if not isinstance(confirm_password, str):
        raise PasswordChangeError(
            "Password confirmation must be a string."
        )

    if not 12 <= len(new_password) <= 128:
        raise PasswordChangeError(
            "Password must contain 12 to 128 characters."
        )

    if not new_password.strip():
        raise PasswordChangeError(
            "Password cannot contain only whitespace."
        )

    if new_password != confirm_password:
        raise PasswordChangeError(
            "Passwords do not match."
        )

    return new_password


# ==========================================
# COMPLETE MANDATORY PASSWORD CHANGE
# ==========================================

def change_temporary_password(
    user_id,
    current_password,
    new_password,
    confirm_password
):

    if type(user_id) is not int or user_id < 1:
        raise PasswordChangeError(
            "Invalid user account."
        )

    user = db.session.get(User, user_id)

    if user is None or not user.account_active:
        raise PasswordChangeError(
            "Account is unavailable."
        )

    if not user.must_change_password:
        raise PasswordChangeError(
            "A mandatory password change is not required."
        )

    if user.is_temporary_password_expired():
        raise PasswordChangeError(
            "Temporary password has expired. "
            "Contact your administrator."
        )

    if (
        not isinstance(current_password, str)
        or not 1 <= len(current_password) <= 128
        or not user.check_password(current_password)
    ):
        raise PasswordChangeError(
            "Current password is incorrect."
        )

    new_password = validate_new_password(
        new_password,
        confirm_password
    )

    if user.check_password(new_password):
        raise PasswordChangeError(
            "New password must be different "
            "from your temporary password."
        )

    # Capture the original account state.
    original_hash = user.password_hash
    original_version = user.session_version

    # Reuse the existing password hashing logic
    # without modifying the persistent user yet.
    password_holder = User()
    password_holder.set_password(new_password)

    try:

        # Conditional update prevents an older password
        # change request from overwriting a newer reset.
        statement = (
            update(User)
            .where(
                User.id == user_id,
                User.account_active.is_(True),
                User.must_change_password.is_(True),
                User.password_hash == original_hash,
                User.session_version == original_version,
                User.temporary_password_expires_at
                > datetime.now(timezone.utc)
            )
            .values(
                password_hash=password_holder.password_hash,
                must_change_password=False,
                temporary_password_expires_at=None,
                session_version=original_version + 1
            )
            .execution_options(
                synchronize_session=False
            )
        )

        result = db.session.execute(statement)

        if result.rowcount != 1:
            raise PasswordChangeError(
                "Account credentials have changed or "
                "expired. Please log in again."
            )

        db.session.commit()

    except Exception:

        db.session.rollback()
        raise

    return {
        "success": True,
        "user_id": user_id,
        "message": (
            "Password changed successfully. "
            "Please log in again."
        )
    }
