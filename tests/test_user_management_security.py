
import unittest

from web import create_app
from web.extensions import db
from web.models import User

from web.services.user_management_service import (
    create_user,
    get_user_by_id,
    update_user,
    disable_user,
    enable_user,
    reset_user_password,
    revoke_user_sessions,
    validate_administrator,
    protect_last_administrator,
    AccountSecurityError,
    DuplicateUserError,
    UserManagementError,
    UserNotFoundError,
)


class TestUserManagementSecurity(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "account-security-test-only",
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

        worker = User(
            full_name="Test Worker",
            username="testworker",
            email="worker@example.com",
            role="worker",
            account_active=True,
            must_change_password=False,
        )

        worker.set_password("PredictX-Test-Worker!")

        db.session.add_all([admin, worker])
        db.session.commit()

        self.admin_id = admin.id
        self.worker_id = worker.id

    def cleanup_database(self):

        try:

            db.session.remove()

            try:
                db.drop_all()
            finally:
                db.engine.dispose()

        finally:
            self.context.pop()

    # ======================================
    # ADMINISTRATOR VALIDATION
    # ======================================

    def test_valid_administrator(self):

        actor = validate_administrator(self.admin_id)

        self.assertEqual(actor.role, "admin")

    def test_worker_cannot_manage_accounts(self):

        with self.assertRaises(AccountSecurityError):

            disable_user(
                self.worker_id,
                self.admin_id
            )

    def test_disabled_administrator_rejected(self):

        admin = get_user_by_id(self.admin_id)

        admin.account_active = False
        db.session.commit()

        with self.assertRaises(AccountSecurityError):

            validate_administrator(self.admin_id)

    def test_pending_password_admin_rejected(self):

        admin = get_user_by_id(self.admin_id)

        admin.must_change_password = True
        db.session.commit()

        with self.assertRaises(AccountSecurityError):

            validate_administrator(self.admin_id)

    # ======================================
    # ACCOUNT UPDATE TESTS
    # ======================================

    def test_update_user_details(self):

        result = update_user(
            self.admin_id,
            self.worker_id,
            "Updated Worker",
            "updated@example.com",
            "worker"
        )

        self.assertEqual(
            result["full_name"],
            "Updated Worker"
        )

        self.assertEqual(
            result["email"],
            "updated@example.com"
        )

    def test_update_preserves_username(self):

        result = update_user(
            self.admin_id,
            self.worker_id,
            "Updated Worker",
            "updated@example.com",
            "worker"
        )

        self.assertEqual(
            result["username"],
            "testworker"
        )

    def test_profile_update_preserves_sessions(self):

        worker = get_user_by_id(self.worker_id)

        old_version = worker.session_version

        update_user(
            self.admin_id,
            self.worker_id,
            "Updated Worker",
            "updated@example.com",
            "worker"
        )

        self.assertEqual(
            worker.session_version,
            old_version
        )

    def test_role_change_invalidates_sessions(self):

        worker = get_user_by_id(self.worker_id)

        old_version = worker.session_version

        result = update_user(
            self.admin_id,
            self.worker_id,
            worker.full_name,
            worker.email,
            "admin"
        )

        self.assertEqual(result["role"], "admin")

        self.assertEqual(
            worker.session_version,
            old_version + 1
        )

    def test_duplicate_email_update_rejected(self):

        with self.assertRaises(DuplicateUserError):

            update_user(
                self.admin_id,
                self.worker_id,
                "Test Worker",
                "admin@example.com",
                "worker"
            )

    def test_invalid_role_update_rejected(self):

        with self.assertRaises(UserManagementError):

            update_user(
                self.admin_id,
                self.worker_id,
                "Test Worker",
                "worker@example.com",
                "superadmin"
            )

    # ======================================
    # ACCOUNT DISABLE AND ENABLE
    # ======================================

    def test_disable_worker(self):

        result = disable_user(
            self.admin_id,
            self.worker_id
        )

        self.assertFalse(result["account_active"])

    def test_disable_invalidates_sessions(self):

        worker = get_user_by_id(self.worker_id)

        old_version = worker.session_version

        disable_user(
            self.admin_id,
            self.worker_id
        )

        self.assertEqual(
            worker.session_version,
            old_version + 1
        )

    def test_disable_already_disabled_rejected(self):

        disable_user(
            self.admin_id,
            self.worker_id
        )

        with self.assertRaises(AccountSecurityError):

            disable_user(
                self.admin_id,
                self.worker_id
            )

    def test_enable_worker(self):

        disable_user(
            self.admin_id,
            self.worker_id
        )

        result = enable_user(
            self.admin_id,
            self.worker_id
        )

        self.assertTrue(result["account_active"])

    def test_enable_invalidates_old_sessions(self):

        disable_user(
            self.admin_id,
            self.worker_id
        )

        worker = get_user_by_id(self.worker_id)

        old_version = worker.session_version

        enable_user(
            self.admin_id,
            self.worker_id
        )

        self.assertEqual(
            worker.session_version,
            old_version + 1
        )

    def test_enable_already_active_rejected(self):

        with self.assertRaises(AccountSecurityError):

            enable_user(
                self.admin_id,
                self.worker_id
            )

    # ======================================
    # SELF-ACCOUNT PROTECTION
    # ======================================

    def test_admin_cannot_disable_self(self):

        with self.assertRaises(AccountSecurityError):

            disable_user(
                self.admin_id,
                self.admin_id
            )

    def test_admin_cannot_demote_self(self):

        with self.assertRaises(AccountSecurityError):

            update_user(
                self.admin_id,
                self.admin_id,
                "Test Administrator",
                "admin@example.com",
                "worker"
            )

    def test_admin_cannot_reset_own_password(self):

        with self.assertRaises(AccountSecurityError):

            reset_user_password(
                self.admin_id,
                self.admin_id
            )

    def test_admin_cannot_revoke_own_sessions(self):

        with self.assertRaises(AccountSecurityError):

            revoke_user_sessions(
                self.admin_id,
                self.admin_id
            )

    # ======================================
    # LAST ADMINISTRATOR PROTECTION
    # ======================================

    def test_last_administrator_protected(self):

        admin = get_user_by_id(self.admin_id)

        with self.assertRaises(AccountSecurityError):

            protect_last_administrator(admin)

    def test_pending_admin_not_counted_as_usable(self):

        create_user(
            "Pending Administrator",
            "pendingadmin",
            "pending@example.com",
            role="admin"
        )

        admin = get_user_by_id(self.admin_id)

        with self.assertRaises(AccountSecurityError):

            protect_last_administrator(admin)

    def test_another_usable_admin_allows_action(self):

        worker = get_user_by_id(self.worker_id)

        worker.role = "admin"
        db.session.commit()

        result = disable_user(
            self.admin_id,
            self.worker_id
        )

        self.assertFalse(result["account_active"])

    # ======================================
    # PASSWORD RESET TESTS
    # ======================================

    def test_password_reset(self):

        result = reset_user_password(
            self.admin_id,
            self.worker_id
        )

        worker = get_user_by_id(self.worker_id)

        self.assertTrue(
            worker.check_password(
                result["temporary_password"]
            )
        )

        self.assertFalse(
            worker.check_password(
                "PredictX-Test-Worker!"
            )
        )

    def test_password_reset_requires_change(self):

        result = reset_user_password(
            self.admin_id,
            self.worker_id
        )

        self.assertTrue(
            result["user"]["must_change_password"]
        )

    def test_password_reset_invalidates_sessions(self):

        worker = get_user_by_id(self.worker_id)

        old_version = worker.session_version

        reset_user_password(
            self.admin_id,
            self.worker_id
        )

        self.assertEqual(
            worker.session_version,
            old_version + 1
        )

    def test_disabled_account_password_reset_rejected(self):

        disable_user(
            self.admin_id,
            self.worker_id
        )

        with self.assertRaises(AccountSecurityError):

            reset_user_password(
                self.admin_id,
                self.worker_id
            )

    # ======================================
    # SESSION REVOCATION
    # ======================================

    def test_revoke_sessions(self):

        worker = get_user_by_id(self.worker_id)

        old_version = worker.session_version

        revoke_user_sessions(
            self.admin_id,
            self.worker_id
        )

        self.assertEqual(
            worker.session_version,
            old_version + 1
        )

        self.assertTrue(worker.account_active)

    # ======================================
    # ERROR HANDLING
    # ======================================

    def test_nonexistent_target_rejected(self):

        with self.assertRaises(UserNotFoundError):

            disable_user(
                self.admin_id,
                99999
            )

    def test_invalid_actor_rejected(self):

        with self.assertRaises(UserNotFoundError):

            disable_user(
                99999,
                self.worker_id
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
