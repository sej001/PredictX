
import unittest

from datetime import datetime, timezone, timedelta

from web import create_app
from web.extensions import db
from web.models import User

from web.services.user_management_service import (
    create_user,
    get_user_by_id,
    reset_user_password,
)


class TestTemporaryPassword(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "temporary-password-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "RATELIMIT_ENABLED": False,
        })

        self.context = self.app.app_context()
        self.context.push()

        self.addCleanup(self.cleanup_database)

        db.create_all()

        admin = User(
            full_name="Test Administrator",
            username="testadmin",
            email="admin@example.com",
            role="admin",
            account_active=True,
            must_change_password=False,
        )

        admin.set_password("PredictX-Test-Admin!")

        db.session.add(admin)
        db.session.commit()

        self.admin_id = admin.id

    def cleanup_database(self):

        try:

            db.session.remove()

            try:
                db.drop_all()
            finally:
                db.engine.dispose()

        finally:
            self.context.pop()

    def create_test_worker(self):

        result = create_user(
            full_name="Test Worker",
            username="testworker",
            email="worker@example.com"
        )

        return get_user_by_id(
            result["user"]["id"]
        )

    def normalize_utc(self, value):

        if value.tzinfo is None:

            return value.replace(
                tzinfo=timezone.utc
            )

        return value.astimezone(timezone.utc)

    # ======================================
    # ACCOUNT CREATION
    # ======================================

    def test_new_account_has_expiration(self):

        worker = self.create_test_worker()

        self.assertIsNotNone(
            worker.temporary_password_expires_at
        )

    def test_expiration_is_24_hours(self):

        before = datetime.now(timezone.utc)

        worker = self.create_test_worker()

        after = datetime.now(timezone.utc)

        expires_at = self.normalize_utc(
            worker.temporary_password_expires_at
        )

        self.assertGreaterEqual(
            expires_at,
            before + timedelta(hours=24)
        )

        self.assertLessEqual(
            expires_at,
            after + timedelta(hours=24)
        )

    def test_new_temporary_password_not_expired(self):

        worker = self.create_test_worker()

        self.assertFalse(
            worker.is_temporary_password_expired()
        )

    def test_expiration_persisted_in_database(self):

        worker = self.create_test_worker()

        worker_id = worker.id

        original_expiration = self.normalize_utc(
            worker.temporary_password_expires_at
        )

        db.session.remove()

        reloaded_worker = get_user_by_id(worker_id)

        self.assertEqual(
            self.normalize_utc(
                reloaded_worker.temporary_password_expires_at
            ),
            original_expiration
        )

    # ======================================
    # EXPIRATION VALIDATION
    # ======================================

    def test_expired_temporary_password(self):

        worker = self.create_test_worker()

        worker.temporary_password_expires_at = (
            datetime.now(timezone.utc)
            - timedelta(seconds=1)
        )

        self.assertTrue(
            worker.is_temporary_password_expired()
        )

    def test_future_expiration(self):

        worker = self.create_test_worker()

        worker.temporary_password_expires_at = (
            datetime.now(timezone.utc)
            + timedelta(hours=1)
        )

        self.assertFalse(
            worker.is_temporary_password_expired()
        )

    def test_missing_expiration_fails_securely(self):

        worker = self.create_test_worker()

        worker.temporary_password_expires_at = None

        self.assertTrue(
            worker.is_temporary_password_expired()
        )

    def test_permanent_password_not_expired(self):

        admin = get_user_by_id(self.admin_id)

        self.assertFalse(
            admin.is_temporary_password_expired()
        )

    def test_naive_datetime_supported(self):

        worker = self.create_test_worker()

        worker.temporary_password_expires_at = (
            datetime.now(timezone.utc)
            + timedelta(hours=1)
        ).replace(tzinfo=None)

        self.assertFalse(
            worker.is_temporary_password_expired()
        )

    def test_expired_naive_datetime(self):

        worker = self.create_test_worker()

        worker.temporary_password_expires_at = (
            datetime.now(timezone.utc)
            - timedelta(hours=1)
        ).replace(tzinfo=None)

        self.assertTrue(
            worker.is_temporary_password_expired()
        )

    # ======================================
    # PASSWORD RESET
    # ======================================

    def test_reset_renews_expiration(self):

        worker = self.create_test_worker()

        worker.temporary_password_expires_at = (
            datetime.now(timezone.utc)
            - timedelta(hours=1)
        )

        db.session.commit()

        reset_user_password(
            self.admin_id,
            worker.id
        )

        self.assertFalse(
            worker.is_temporary_password_expired()
        )

    def test_reset_requires_password_change(self):

        worker = self.create_test_worker()

        worker.must_change_password = False
        worker.temporary_password_expires_at = None

        db.session.commit()

        reset_user_password(
            self.admin_id,
            worker.id
        )

        self.assertTrue(
            worker.must_change_password
        )

        self.assertIsNotNone(
            worker.temporary_password_expires_at
        )

    def test_reset_invalidates_sessions(self):

        worker = self.create_test_worker()

        old_version = worker.session_version

        reset_user_password(
            self.admin_id,
            worker.id
        )

        self.assertEqual(
            worker.session_version,
            old_version + 1
        )

    def test_reset_password_is_hashed(self):

        worker = self.create_test_worker()

        result = reset_user_password(
            self.admin_id,
            worker.id
        )

        temporary_password = result["temporary_password"]

        self.assertNotEqual(
            worker.password_hash,
            temporary_password
        )

        self.assertTrue(
            worker.check_password(temporary_password)
        )

    def test_expiration_in_serialized_account(self):

        result = create_user(
            "Test Worker",
            "testworker",
            "worker@example.com"
        )

        self.assertIsNotNone(
            result["user"]["temporary_password_expires_at"]
        )

        self.assertNotIn(
            "password_hash",
            result["user"]
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
