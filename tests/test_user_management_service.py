
import unittest

from web import create_app
from web.extensions import db
from web.models import User

from web.services.user_management_service import (
    create_user,
    get_users,
    get_user_statistics,
    get_user_by_id,
    UserManagementError,
    DuplicateUserError,
    UserNotFoundError,
)


class TestUserManagementService(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "user-management-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "RATELIMIT_ENABLED": False,
        })

        self.context = self.app.app_context()
        self.context.push()

        self.addCleanup(self.cleanup_database)

        db.create_all()

        self.admin = User(
            full_name="Test Administrator",
            username="testadmin",
            email="admin@example.com",
            role="admin",
            account_active=True,
            must_change_password=False,
        )

        self.admin.set_password(
            "PredictX-Test-Password!"
        )

        db.session.add(self.admin)
        db.session.commit()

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

        return create_user(
            full_name="Test Worker",
            username="testworker",
            email="worker@example.com",
            role="worker"
        )

    def test_create_user(self):

        result = self.create_test_worker()

        self.assertEqual(
            result["user"]["username"],
            "testworker"
        )

        self.assertEqual(
            result["user"]["role"],
            "worker"
        )

    def test_password_is_hashed(self):

        result = self.create_test_worker()

        user = get_user_by_id(
            result["user"]["id"]
        )

        password = result["temporary_password"]

        self.assertNotEqual(
            user.password_hash,
            password
        )

        self.assertTrue(
            user.check_password(password)
        )

    def test_mandatory_password_change(self):

        result = self.create_test_worker()

        self.assertTrue(
            result["user"]["must_change_password"]
        )

    def test_sensitive_fields_not_serialized(self):

        result = self.create_test_worker()

        self.assertNotIn(
            "password_hash",
            result["user"]
        )

        self.assertNotIn(
            "session_version",
            result["user"]
        )

        self.assertNotIn(
            "temporary_password",
            get_users()["users"][0]
        )

    def test_duplicate_username(self):

        self.create_test_worker()

        with self.assertRaises(DuplicateUserError):

            create_user(
                "Another Worker",
                "TESTWORKER",
                "another@example.com"
            )

    def test_duplicate_email(self):

        self.create_test_worker()

        with self.assertRaises(DuplicateUserError):

            create_user(
                "Another Worker",
                "anotherworker",
                "WORKER@example.com"
            )

    def test_invalid_username(self):

        with self.assertRaises(UserManagementError):

            create_user(
                "Test Worker",
                "invalid username!",
                "worker@example.com"
            )

    def test_invalid_email(self):

        with self.assertRaises(UserManagementError):

            create_user(
                "Test Worker",
                "testworker",
                "invalid-email"
            )

    def test_invalid_role(self):

        with self.assertRaises(UserManagementError):

            create_user(
                "Test Worker",
                "testworker",
                "worker@example.com",
                role="superadmin"
            )

    def test_invalid_full_name(self):

        with self.assertRaises(UserManagementError):

            create_user(
                "",
                "testworker",
                "worker@example.com"
            )

    def test_normalized_account_details(self):

        result = create_user(
            "  Test Worker  ",
            "  TESTWORKER  ",
            "  WORKER@EXAMPLE.COM  "
        )

        user = result["user"]

        self.assertEqual(
            user["full_name"], "Test Worker"
        )

        self.assertEqual(
            user["username"], "testworker"
        )

        self.assertEqual(
            user["email"], "worker@example.com"
        )

    def test_user_statistics(self):

        self.create_test_worker()

        stats = get_user_statistics()

        self.assertEqual(stats["total_users"], 2)
        self.assertEqual(stats["active_users"], 2)
        self.assertEqual(stats["disabled_users"], 0)
        self.assertEqual(stats["administrators"], 1)
        self.assertEqual(stats["workers"], 1)
        self.assertEqual(stats["active_administrators"], 1)

        self.assertEqual(
            stats["password_change_required"], 1
        )

    def test_search_users(self):

        self.create_test_worker()

        result = get_users(search="WORKER")

        self.assertEqual(
            result["pagination"]["total"], 1
        )

        self.assertEqual(
            result["users"][0]["username"],
            "testworker"
        )

    def test_role_filter(self):

        self.create_test_worker()

        result = get_users(role="admin")

        self.assertEqual(
            result["pagination"]["total"], 1
        )

        self.assertEqual(
            result["users"][0]["role"], "admin"
        )

    def test_status_filter(self):

        result = self.create_test_worker()

        user = get_user_by_id(
            result["user"]["id"]
        )

        user.account_active = False
        user.invalidate_sessions()

        db.session.commit()

        result = get_users(status="disabled")

        self.assertEqual(
            result["pagination"]["total"], 1
        )

        self.assertFalse(
            result["users"][0]["account_active"]
        )

    def test_pagination(self):

        self.create_test_worker()

        result = get_users(
            page=1,
            per_page=1
        )

        self.assertEqual(len(result["users"]), 1)

        self.assertEqual(
            result["pagination"]["total"], 2
        )

        self.assertEqual(
            result["pagination"]["pages"], 2
        )

        self.assertTrue(
            result["pagination"]["has_next"]
        )

    def test_invalid_pagination(self):

        with self.assertRaises(UserManagementError):
            get_users(page=0)

        with self.assertRaises(UserManagementError):
            get_users(per_page=101)

    def test_invalid_status_filter(self):

        with self.assertRaises(UserManagementError):
            get_users(status="unknown")

    def test_user_not_found(self):

        with self.assertRaises(UserNotFoundError):
            get_user_by_id(99999)

    def test_invalid_user_id(self):

        with self.assertRaises(UserManagementError):
            get_user_by_id(-1)


if __name__ == "__main__":

    unittest.main(verbosity=2)
