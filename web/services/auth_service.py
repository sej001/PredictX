from secrets import token_urlsafe

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from web.extensions import db
from web.models import User


# Dummy hash helps reduce username enumeration
# through password verification timing.
DUMMY_PASSWORD_HASH = generate_password_hash(
    token_urlsafe(32),
    method="scrypt"
)


def authenticate_user(username, password):

    # Validate input types
    if not isinstance(username, str):
        return None

    if not isinstance(password, str):
        return None

    # Normalize username
    username = username.strip().lower()

    # Validate input lengths
    if not 3 <= len(username) <= 50:
        return None

    if not 1 <= len(password) <= 128:
        return None

    # Retrieve user account
    user = db.session.execute(
        db.select(User).where(
            User.username == username
        )
    ).scalar_one_or_none()

    # Handle unknown usernames
    if user is None:

        check_password_hash(
            DUMMY_PASSWORD_HASH,
            password
        )

        return None

    # Verify password
    if not user.check_password(password):
        return None

    # Reject disabled accounts
    if not user.is_active:
        return None

    return user