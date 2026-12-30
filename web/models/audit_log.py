from datetime import datetime, timezone

from web.extensions import db


class AuditLog(db.Model):

    __tablename__ = "audit_logs"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    actor_id = db.Column(
        db.Integer,
        nullable=True
    )

    username = db.Column(
        db.String(50),
        nullable=False
    )

    role = db.Column(
        db.String(20),
        nullable=False
    )

    action = db.Column(
        db.String(100),
        nullable=False
    )

    target = db.Column(
        db.String(150),
        nullable=True
    )

    status_code = db.Column(
        db.Integer,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
        default=lambda: datetime.now(timezone.utc)
    )