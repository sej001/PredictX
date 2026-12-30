
import re
import secrets

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from web.extensions import db
from web.models import User

from config.permissions import is_valid_role


# ==========================================
# CUSTOM EXCEPTIONS
# ==========================================

class UserManagementError(ValueError):
    pass


class UserNotFoundError(UserManagementError):
    pass


class DuplicateUserError(UserManagementError):
    pass


# ==========================================
# ACCOUNT VALIDATION
# ==========================================

def validate_full_name(full_name):

    if not isinstance(full_name, str):
        raise UserManagementError(
            "Full name must be a string."
        )

    full_name = full_name.strip()

    if not 2 <= len(full_name) <= 100:
        raise UserManagementError(
            "Full name must contain 2 to 100 characters."
        )

    return full_name


def validate_username(username):

    if not isinstance(username, str):
        raise UserManagementError(
            "Username must be a string."
        )

    username = username.strip().lower()

    if not re.fullmatch(
        r"[a-z0-9_.-]{3,50}",
        username
    ):
        raise UserManagementError(
            "Username must contain 3 to 50 characters "
            "using letters, numbers, underscores, "
            "dots or hyphens."
        )

    return username


def validate_email(email):

    if not isinstance(email, str):
        raise UserManagementError(
            "Email must be a string."
        )

    email = email.strip().lower()

    if len(email) > 254 or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email
    ):
        raise UserManagementError(
            "Enter a valid email address."
        )

    return email


def validate_role(role):

    if not is_valid_role(role):
        raise UserManagementError(
            "Role must be admin or worker."
        )

    return role


# ==========================================
# USER SERIALIZATION
# ==========================================

def serialize_user(user):

    return {
        "id": user.id,
        "full_name": user.full_name,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "account_active": user.account_active,
        "must_change_password": user.must_change_password,
                "temporary_password_expires_at": (
            user.temporary_password_expires_at.isoformat()
            if user.temporary_password_expires_at
            else None
        ),
        "theme": user.theme,
        "language": user.language,

        "created_at": (
            user.created_at.isoformat()
            if user.created_at else None
        ),

        "last_login": (
            user.last_login.isoformat()
            if user.last_login else None
        ),
    }


# ==========================================
# GET USER BY ID
# ==========================================

def get_user_by_id(user_id):

    if type(user_id) is not int or user_id < 1:
        raise UserManagementError(
            "Invalid user ID."
        )

    user = db.session.get(User, user_id)

    if user is None:
        raise UserNotFoundError(
            "User account was not found."
        )

    return user


# ==========================================
# USER STATISTICS
# ==========================================

def get_user_statistics():

    total_users = User.query.count()

    active_users = User.query.filter_by(
        account_active=True
    ).count()

    disabled_users = User.query.filter_by(
        account_active=False
    ).count()

    administrators = User.query.filter_by(
        role="admin"
    ).count()

    workers = User.query.filter_by(
        role="worker"
    ).count()

    active_administrators = User.query.filter_by(
        role="admin",
        account_active=True,
        must_change_password=False
    ).count()

    password_change_required = User.query.filter_by(
        must_change_password=True
    ).count()

    return {
        "total_users": total_users,
        "active_users": active_users,
        "disabled_users": disabled_users,
        "administrators": administrators,
        "workers": workers,
        "active_administrators": active_administrators,
        "password_change_required": password_change_required,
    }


# ==========================================
# SEARCH, FILTER AND PAGINATION
# ==========================================

def get_users(
    search="",
    role=None,
    status=None,
    page=1,
    per_page=10
):

    if not isinstance(search, str):
        raise UserManagementError(
            "Search must be a string."
        )

    search = search.strip()

    if len(search) > 254:
        raise UserManagementError(
            "Search query is too long."
        )

    if type(page) is not int or page < 1:
        raise UserManagementError(
            "Page must be a positive integer."
        )

    if type(per_page) is not int or not 1 <= per_page <= 100:
        raise UserManagementError(
            "Page size must be between 1 and 100."
        )

    query = User.query

    # Search by name, username or email
    if search:

        search = search.lower()

        query = query.filter(
            or_(
                func.lower(User.full_name).contains(
                    search, autoescape=True
                ),
                func.lower(User.username).contains(
                    search, autoescape=True
                ),
                func.lower(User.email).contains(
                    search, autoescape=True
                )
            )
        )

    # Filter by account role
    if role is not None:

        validate_role(role)

        query = query.filter(
            User.role == role
        )

    # Filter by account status
    if status is not None:

        if status not in ("active", "disabled"):
            raise UserManagementError(
                "Status must be active or disabled."
            )

        query = query.filter(
            User.account_active == (status == "active")
        )

    # Newest accounts first
    query = query.order_by(
        User.created_at.desc(),
        User.id.desc()
    )

    pagination = query.paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    return {
        "users": [
            serialize_user(user)
            for user in pagination.items
        ],

        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
        },
    }


# ==========================================
# DUPLICATE ACCOUNT VALIDATION
# ==========================================

def check_duplicate_user(
    username,
    email,
    exclude_user_id=None
):

    query = User.query

    if exclude_user_id is not None:

        query = query.filter(
            User.id != exclude_user_id
        )

    existing_username = query.filter(
        func.lower(User.username) == username.lower()
    ).first()

    if existing_username:
        raise DuplicateUserError(
            "This username is already registered."
        )

    existing_email = query.filter(
        func.lower(User.email) == email.lower()
    ).first()

    if existing_email:
        raise DuplicateUserError(
            "This email address is already registered."
        )


# ==========================================
# TEMPORARY PASSWORD GENERATION
# ==========================================

def generate_temporary_password():

    return secrets.token_urlsafe(18)


# ==========================================
# CREATE USER ACCOUNT
# ==========================================

def create_user(
    full_name,
    username,
    email,
    role="worker"
):

    full_name = validate_full_name(full_name)
    username = validate_username(username)
    email = validate_email(email)
    role = validate_role(role)

    check_duplicate_user(
        username=username,
        email=email
    )

    temporary_password = generate_temporary_password()

    user = User(
        full_name=full_name,
        username=username,
        email=email,
        role=role,
        account_active=True,
        must_change_password=True,
        theme="dark",
        language="en",
    )

    user.set_temporary_password(temporary_password)

    try:

        db.session.add(user)
        db.session.flush()

        user_data = serialize_user(user)

        db.session.commit()

    except IntegrityError as error:

        db.session.rollback()

        raise DuplicateUserError(
            "Account creation failed because of "
            "a database constraint."
        ) from error

    except Exception:

        db.session.rollback()
        raise

    return {
        "user": user_data,
        "temporary_password": temporary_password,
    }

# ==========================================
# ACCOUNT SECURITY EXCEPTIONS
# ==========================================

class AccountSecurityError(UserManagementError):
    pass


# ==========================================
# ADMINISTRATOR VALIDATION
# ==========================================

def validate_administrator(actor_id):

    actor = get_user_by_id(actor_id)

    if (
        actor.role != "admin"
        or not actor.account_active
        or actor.must_change_password
    ):
        raise AccountSecurityError(
            "Administrator privileges are required."
        )

    return actor


# ==========================================
# SELF-ACCOUNT PROTECTION
# ==========================================

def prevent_self_action(actor, target, action):

    if actor.id == target.id:

        raise AccountSecurityError(
            f"You cannot {action} your own account "
            "through user management."
        )


# ==========================================
# LAST ADMINISTRATOR PROTECTION
# ==========================================

def protect_last_administrator(user):

    if (
        user.role == "admin"
        and user.account_active
        and not user.must_change_password
    ):

        remaining_admins = User.query.filter(
            User.id != user.id,
            User.role == "admin",
            User.account_active.is_(True),
            User.must_change_password.is_(False)
        ).count()

        if remaining_admins == 0:

            raise AccountSecurityError(
                "At least one usable administrator "
                "account must remain available."
            )


# ==========================================
# COMMIT ACCOUNT CHANGES
# ==========================================

def commit_user_changes(user):

    try:

        db.session.flush()

        user_data = serialize_user(user)

        db.session.commit()

        return user_data

    except IntegrityError as error:

        db.session.rollback()

        raise DuplicateUserError(
            "Account update violated a database constraint."
        ) from error

    except Exception:

        db.session.rollback()
        raise


# ==========================================
# UPDATE USER ACCOUNT
# ==========================================

def update_user(
    actor_id,
    user_id,
    full_name,
    email,
    role
):

    actor = validate_administrator(actor_id)
    user = get_user_by_id(user_id)

    full_name = validate_full_name(full_name)
    email = validate_email(email)
    role = validate_role(role)

    role_changed = user.role != role

    if role_changed:

        prevent_self_action(
            actor, user, "change the role of"
        )

        if user.role == "admin":

            protect_last_administrator(user)

    check_duplicate_user(
        username=user.username,
        email=email,
        exclude_user_id=user.id
    )

    user.full_name = full_name
    user.email = email
    user.role = role

    if role_changed:

        user.invalidate_sessions()

    return commit_user_changes(user)


# ==========================================
# DISABLE USER ACCOUNT
# ==========================================

def disable_user(actor_id, user_id):

    actor = validate_administrator(actor_id)
    user = get_user_by_id(user_id)

    prevent_self_action(actor, user, "disable")

    if not user.account_active:

        raise AccountSecurityError(
            "This account is already disabled."
        )

    protect_last_administrator(user)

    user.account_active = False

    user.invalidate_sessions()

    return commit_user_changes(user)


# ==========================================
# ENABLE USER ACCOUNT
# ==========================================

def enable_user(actor_id, user_id):

    validate_administrator(actor_id)

    user = get_user_by_id(user_id)

    if user.account_active:

        raise AccountSecurityError(
            "This account is already active."
        )

    user.account_active = True

    # Prevent previously issued sessions from
    # becoming valid again.
    user.invalidate_sessions()

    return commit_user_changes(user)


# ==========================================
# RESET USER PASSWORD
# ==========================================

def reset_user_password(actor_id, user_id):

    actor = validate_administrator(actor_id)
    user = get_user_by_id(user_id)

    prevent_self_action(
        actor, user, "reset the password of"
    )

    if not user.account_active:

        raise AccountSecurityError(
            "Enable this account before resetting "
            "its password."
        )

    protect_last_administrator(user)

    temporary_password = generate_temporary_password()

    # Set temporary password and renew expiration.
    # Existing sessions are automatically invalidated.
    user.set_temporary_password(temporary_password)

    user_data = commit_user_changes(user)

    return {
        "user": user_data,
        "temporary_password": temporary_password,
    }


# ==========================================
# REVOKE USER SESSIONS
# ==========================================

def revoke_user_sessions(actor_id, user_id):

    actor = validate_administrator(actor_id)
    user = get_user_by_id(user_id)

    prevent_self_action(
        actor, user, "revoke sessions for"
    )

    user.invalidate_sessions()

    return commit_user_changes(user)
