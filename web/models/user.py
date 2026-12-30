from datetime import datetime, timezone, timedelta

from flask_login import UserMixin
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from web.extensions import db


class User(UserMixin, db.Model):

    __tablename__ = "users"

    # Account identification
    id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(
        db.String(100),
        nullable=False
    )

    username = db.Column(
        db.String(50),
        unique=True,
        nullable=False,
        index=True
    )

    email = db.Column(
        db.String(254),
        unique=True,
        nullable=False
    )

    # Authentication
    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="worker"
    )

    account_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    must_change_password = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    temporary_password_expires_at = db.Column(
    db.DateTime(timezone=True),
    nullable=True
    )
    # Personal preferences
    theme = db.Column(
        db.String(10),
        nullable=False,
        default="dark"
    )

    language = db.Column(
        db.String(5),
        nullable=False,
        default="en"
    )

    # Account timestamps
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    last_login = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    session_version = db.Column(
    db.Integer,
    nullable=False,
    default=1,
    server_default="1"
)

    # Database constraints
    __table_args__ = (
        db.CheckConstraint(
            "role IN ('admin', 'worker')",
            name="valid_user_role"
        ),
        db.CheckConstraint(
            "theme IN ('light', 'dark')",
            name="valid_user_theme"
        ),
        db.CheckConstraint(
            "language IN ('en', 'hi', 'ja')",
            name="valid_user_language"
        ),
    )

    # Account properties
    @property
    def is_active(self):
        return self.account_active

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def is_worker(self):
        return self.role == "worker"

    # Password hashing
    def set_password(self, password):

        if not isinstance(password, str):

            raise ValueError(
                "Password must be a string."
            )

        if len(password) < 12:

            raise ValueError(
                "Password must contain at least 12 characters."
            )

        if len(password) > 128:

            raise ValueError(
                "Password cannot exceed 128 characters."
            )

        existing_password = bool(self.password_hash)

        self.password_hash = generate_password_hash(
            password,
            method="scrypt"
        )

        if existing_password:

            self.invalidate_sessions()
    
    # Password verification
    def check_password(self, password):

        if not isinstance(password, str):
            return False

        if not self.password_hash:
            return False

        if len(password) > 128:
            return False

        return check_password_hash(
            self.password_hash,
            password
        )

    def invalidate_sessions(self):

        self.session_version = (
            self.session_version or 0
        ) + 1

    
    # ==========================================
    # TEMPORARY PASSWORD MANAGEMENT
    # ==========================================

    def set_temporary_password(self, password):

        self.set_password(password)

        self.must_change_password = True

        self.temporary_password_expires_at = (
            datetime.now(timezone.utc)
            + timedelta(hours=24)
        )

    def is_temporary_password_expired(self):

        if not self.must_change_password:
            return False

        expires_at = self.temporary_password_expires_at

        # Missing expiration must fail securely.
        if expires_at is None:
            return True

        # SQLite may return a timezone-naive datetime.
        # Our database timestamps are stored in UTC.
        if expires_at.tzinfo is None:

            expires_at = expires_at.replace(
                tzinfo=timezone.utc
            )

        return datetime.now(timezone.utc) >= expires_at


    def __repr__(self):
        return f"<User {self.username}>"