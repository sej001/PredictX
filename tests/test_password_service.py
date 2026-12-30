
import unittest

from datetime import datetime, timezone, timedelta

from web import create_app
from web.extensions import db
from web.models import User

from web.services.user_management_service import (
    create_user,
    get_user_by_id,
)

from web.services.password_service import (
    validate_new_password,
    change_temporary_password,
    PasswordChangeError,
)


class TestPasswordService(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "password-service-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "RATELIMIT_ENABLED": False,
        })

        self.context = self.app.app_context()
        self.context.push()

        self.addCleanup(self.cleanup_database)

        db.create_all()

        result = create_user(
            full_name="Test Worker",
            username="testworker",
            email="worker@example.com"
        )

        self.user_id = result["user"]["id"]

        self.temporary_password = (
            result["temporary_password"]
        )

        self.new_password = "PredictX-New-Password!"

    def cleanup_database(self):

        try:

            db.session.remove()

            try:
                db.drop_all()
            finally:
                db.engine.dispose()

        finally:
            self.context.pop()

    def change_password(self):

        return change_temporary_password(
            self.user_id,
            self.temporary_password,
            self.new_password,
            self.new_password
        )

    # ======================================
    # SUCCESSFUL PASSWORD CHANGE
    # ======================================

    def test_successful_password_change(self):

        result = self.change_password()

        self.assertTrue(result["success"])

    def test_new_password_is_valid(self):

        self.change_password()

        user = get_user_by_id(self.user_id)

        self.assertTrue(
            user.check_password(self.new_password)
        )

    def test_old_password_is_invalid(self):

        self.change_password()

        user = get_user_by_id(self.user_id)

        self.assertFalse(
            user.check_password(
                self.temporary_password
            )
        )

    def test_password_change_flag_cleared(self):

        self.change_password()

        user = get_user_by_id(self.user_id)

        self.assertFalse(
            user.must_change_password
        )

    def test_expiration_cleared(self):

        self.change_password()

        user = get_user_by_id(self.user_id)

        self.assertIsNone(
            user.temporary_password_expires_at
        )

    def test_sessions_invalidated(self):

        user = get_user_by_id(self.user_id)

        old_version = user.session_version

        self.change_password()

        self.assertEqual(
            user.session_version,
            old_version + 1
        )

    def test_new_password_is_hashed(self):

        self.change_password()

        user = get_user_by_id(self.user_id)

        self.assertNotEqual(
            user.password_hash,
            self.new_password
        )

    # ======================================
    # PASSWORD VALIDATION
    # ======================================

    def test_short_password_rejected(self):

        with self.assertRaises(PasswordChangeError):

            validate_new_password(
                "short",
                "short"
            )

    def test_long_password_rejected(self):

        password = "a" * 129

        with self.assertRaises(PasswordChangeError):

            validate_new_password(
                password,
                password
            )

    def test_password_mismatch_rejected(self):

        with self.assertRaises(PasswordChangeError):

            validate_new_password(
                self.new_password,
                "Different-Password!"
            )

    def test_invalid_password_type(self):

        with self.assertRaises(PasswordChangeError):

            validate_new_password(None, None)

    def test_whitespace_password_rejected(self):

        with self.assertRaises(PasswordChangeError):

            validate_new_password(
                " " * 12,
                " " * 12
            )

    def test_wrong_current_password_rejected(self):

        with self.assertRaises(PasswordChangeError):

            change_temporary_password(
                self.user_id,
                "Wrong-Password!",
                self.new_password,
                self.new_password
            )

    def test_temporary_password_reuse_rejected(self):

        with self.assertRaises(PasswordChangeError):

            change_temporary_password(
                self.user_id,
                self.temporary_password,
                self.temporary_password,
                self.temporary_password
            )

    # ======================================
    # ACCOUNT SECURITY
    # ======================================

    def test_expired_password_rejected(self):

        user = get_user_by_id(self.user_id)

        user.temporary_password_expires_at = (
            datetime.now(timezone.utc)
            - timedelta(hours=1)
        )

        db.session.commit()

        with self.assertRaises(PasswordChangeError):

            self.change_password()

    def test_missing_expiration_rejected(self):

        user = get_user_by_id(self.user_id)

        user.temporary_password_expires_at = None

        db.session.commit()

        with self.assertRaises(PasswordChangeError):

            self.change_password()

    def test_disabled_account_rejected(self):

        user = get_user_by_id(self.user_id)

        user.account_active = False

        db.session.commit()

        with self.assertRaises(PasswordChangeError):

            self.change_password()

    def test_repeated_password_change_rejected(self):

        self.change_password()

        with self.assertRaises(PasswordChangeError):

            self.change_password()

    def test_nonexistent_account_rejected(self):

        with self.assertRaises(PasswordChangeError):

            change_temporary_password(
                99999,
                self.temporary_password,
                self.new_password,
                self.new_password
            )

    def test_invalid_user_id_rejected(self):

        with self.assertRaises(PasswordChangeError):

            change_temporary_password(
                -1,
                self.temporary_password,
                self.new_password,
                self.new_password
            )

    def test_failed_change_preserves_account(self):

        user = get_user_by_id(self.user_id)

        original_hash = user.password_hash
        original_version = user.session_version
        original_expiration = (
            user.temporary_password_expires_at
        )

        with self.assertRaises(PasswordChangeError):

            change_temporary_password(
                self.user_id,
                "Wrong-Password!",
                self.new_password,
                self.new_password
            )

        db.session.remove()

        user = get_user_by_id(self.user_id)

        self.assertEqual(
            user.password_hash,
            original_hash
        )

        self.assertEqual(
            user.session_version,
            original_version
        )

        self.assertEqual(
            user.temporary_password_expires_at,
            original_expiration
        )

        self.assertTrue(
            user.must_change_password
        )

    def test_password_change_persisted(self):

        self.change_password()

        db.session.remove()

        user = get_user_by_id(self.user_id)

        self.assertFalse(
            user.must_change_password
        )

        self.assertIsNone(
            user.temporary_password_expires_at
        )

        self.assertTrue(
            user.check_password(self.new_password)
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
