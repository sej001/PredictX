
import re
import time
import unittest

from datetime import datetime, timezone, timedelta

from web import create_app
from web.extensions import db, limiter
from web.models import User

from web.services.user_management_service import (
    create_user
)


class TestPasswordChangeRoutes(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "password-route-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "RATELIMIT_ENABLED": True,
        })

        self.addCleanup(self.cleanup_database)

        with self.app.app_context():

            limiter.reset()

            db.create_all()

            result = create_user(
                "Test Worker",
                "testworker",
                "worker@example.com"
            )

            self.user_id = result["user"]["id"]

            self.temporary_password = (
                result["temporary_password"]
            )

        self.new_password = "PredictX-New-Password!"

        self.client = self.app.test_client()

    def cleanup_database(self):

        with self.app.app_context():

            limiter.reset()

            db.session.remove()

            try:
                db.drop_all()
            finally:
                db.engine.dispose()

    # ======================================
    # TEST HELPERS
    # ======================================

    def get_csrf_token(self, path="/login"):

        response = self.client.get(path)

        self.assertEqual(
            response.status_code,
            200
        )

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            response.get_data(as_text=True)
        )

        self.assertIsNotNone(match)

        return match.group(1)

    def login(self, password=None):

        if password is None:

            password = self.temporary_password

        return self.client.post(
            "/login",
            data={
                "username": "testworker",
                "password": password,
                "csrf_token": self.get_csrf_token()
            }
        )

    def restricted_login(self):

        response = self.login()

        self.assertEqual(
            response.status_code,
            302
        )

        self.assertTrue(
            response.location.endswith(
                "/change-password"
            )
        )

    def submit_password_change(self, **overrides):

        data = {
            "current_password": self.temporary_password,
            "new_password": self.new_password,
            "confirm_password": self.new_password,
            "csrf_token": self.get_csrf_token(
                "/change-password"
            )
        }

        data.update(overrides)

        return self.client.post(
            "/change-password",
            data=data
        )

    # ======================================
    # LOGIN AND RESTRICTED ACCESS
    # ======================================

    def test_temporary_password_login(self):

        self.restricted_login()

        with self.client.session_transaction() as data:

            self.assertIn(
                "restricted_auth",
                data
            )

            self.assertNotIn(
                "_user_id",
                data
            )

    def test_password_change_page(self):

        self.restricted_login()

        response = self.client.get(
            "/change-password"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            b"Secure your account",
            response.data
        )

    def test_page_requires_restricted_session(self):

        response = self.client.get(
            "/change-password"
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith("/login")
        )

    def test_login_redirects_restricted_user(self):

        self.restricted_login()

        response = self.client.get("/login")

        self.assertTrue(
            response.location.endswith(
                "/change-password"
            )
        )

    def test_expired_temporary_login_rejected(self):

        with self.app.app_context():

            user = db.session.get(
                User,
                self.user_id
            )

            user.temporary_password_expires_at = (
                datetime.now(timezone.utc)
                - timedelta(hours=1)
            )

            db.session.commit()

        response = self.login()

        self.assertEqual(
            response.status_code,
            403
        )

        with self.client.session_transaction() as data:

            self.assertNotIn(
                "restricted_auth",
                data
            )

    def test_missing_expiration_rejected(self):

        with self.app.app_context():

            user = db.session.get(
                User,
                self.user_id
            )

            user.temporary_password_expires_at = None

            db.session.commit()

        response = self.login()

        self.assertEqual(response.status_code, 403)

    def test_dashboard_blocked(self):

        self.restricted_login()

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith(
                "/change-password"
            )
        )

    def test_machine_api_blocked(self):

        self.restricted_login()

        response = self.client.get(
            "/api/machines/MACHINE-001/latest"
        )

        self.assertEqual(response.status_code, 403)

    # ======================================
    # PASSWORD CHANGE VALIDATION
    # ======================================

    def test_wrong_current_password(self):

        self.restricted_login()

        response = self.submit_password_change(
            current_password="Wrong-Password!"
        )

        self.assertEqual(response.status_code, 400)

    def test_password_mismatch(self):

        self.restricted_login()

        response = self.submit_password_change(
            confirm_password="Different-Password!"
        )

        self.assertEqual(response.status_code, 400)

    def test_short_password(self):

        self.restricted_login()

        response = self.submit_password_change(
            new_password="short",
            confirm_password="short"
        )

        self.assertEqual(response.status_code, 400)

    def test_password_reuse_rejected(self):

        self.restricted_login()

        response = self.submit_password_change(
            new_password=self.temporary_password,
            confirm_password=self.temporary_password
        )

        self.assertEqual(response.status_code, 400)

    def test_failed_change_preserves_session(self):

        self.restricted_login()

        self.submit_password_change(
            current_password="Wrong-Password!"
        )

        with self.client.session_transaction() as data:

            self.assertIn(
                "restricted_auth",
                data
            )

    # ======================================
    # CSRF PROTECTION
    # ======================================

    def test_missing_csrf_rejected(self):

        self.restricted_login()

        response = self.client.post(
            "/change-password",
            data={
                "current_password": self.temporary_password,
                "new_password": self.new_password,
                "confirm_password": self.new_password
            }
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_csrf_rejected(self):

        self.restricted_login()

        response = self.submit_password_change(
            csrf_token="invalid-token"
        )

        self.assertEqual(response.status_code, 400)

    def test_cancel_without_csrf_rejected(self):

        self.restricted_login()

        response = self.client.post(
            "/cancel-password-change"
        )

        self.assertEqual(response.status_code, 400)

    # ======================================
    # SUCCESSFUL PASSWORD CHANGE
    # ======================================

    def test_successful_password_change(self):

        self.restricted_login()

        response = self.submit_password_change()

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith("/login")
        )

    def test_success_clears_session(self):

        self.restricted_login()

        self.submit_password_change()

        with self.client.session_transaction() as data:

            self.assertNotIn(
                "restricted_auth",
                data
            )

            self.assertNotIn(
                "_user_id",
                data
            )

    def test_database_updated(self):

        self.restricted_login()

        self.submit_password_change()

        with self.app.app_context():

            user = db.session.get(
                User,
                self.user_id
            )

            self.assertFalse(
                user.must_change_password
            )

            self.assertIsNone(
                user.temporary_password_expires_at
            )

            self.assertTrue(
                user.check_password(
                    self.new_password
                )
            )

    def test_old_password_login_rejected(self):

        self.restricted_login()

        self.submit_password_change()

        response = self.login(
            self.temporary_password
        )

        self.assertEqual(response.status_code, 401)

    def test_new_password_unlocks_dashboard(self):

        self.restricted_login()

        self.submit_password_change()

        response = self.login(
            self.new_password
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith("/dashboard")
        )

        dashboard = self.client.get("/dashboard")

        self.assertEqual(
            dashboard.status_code,
            200
        )

    def test_no_automatic_full_login(self):

        self.restricted_login()

        self.submit_password_change()

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)

        self.assertIn(
            "/login",
            response.location
        )

    # ======================================
    # CANCELLATION AND EXPIRATION
    # ======================================

    def test_cancel_password_change(self):

        self.restricted_login()

        response = self.client.post(
            "/cancel-password-change",
            data={
                "csrf_token": self.get_csrf_token(
                    "/change-password"
                )
            }
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith("/login")
        )

        with self.client.session_transaction() as data:

            self.assertNotIn(
                "restricted_auth",
                data
            )

    def test_cancel_preserves_temporary_password(self):

        self.restricted_login()

        self.client.post(
            "/cancel-password-change",
            data={
                "csrf_token": self.get_csrf_token(
                    "/change-password"
                )
            }
        )

        with self.app.app_context():

            user = db.session.get(
                User,
                self.user_id
            )

            self.assertTrue(
                user.must_change_password
            )

            self.assertTrue(
                user.check_password(
                    self.temporary_password
                )
            )

    def test_expired_restricted_session(self):

        self.restricted_login()

        with self.client.session_transaction() as data:

            restricted = data["restricted_auth"]

            restricted["created_at"] = time.time() - 601

            data["restricted_auth"] = restricted

        response = self.client.get(
            "/change-password"
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith("/login")
        )

    def test_revoked_restricted_session(self):

        self.restricted_login()

        with self.app.app_context():

            user = db.session.get(
                User,
                self.user_id
            )

            user.invalidate_sessions()

            db.session.commit()

        response = self.client.get(
            "/change-password"
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith("/login")
        )

    # ======================================
    # RATE LIMITING
    # ======================================

    def test_password_change_rate_limit(self):

        self.restricted_login()

        token = self.get_csrf_token(
            "/change-password"
        )

        data = {
            "current_password": "Wrong-Password!",
            "new_password": self.new_password,
            "confirm_password": self.new_password,
            "csrf_token": token
        }

        for _ in range(5):

            response = self.client.post(
                "/change-password",
                data=data
            )

            self.assertEqual(
                response.status_code,
                400
            )

        response = self.client.post(
            "/change-password",
            data=data
        )

        self.assertEqual(response.status_code, 429)

    def test_get_page_not_rate_limited(self):

        self.restricted_login()

        for _ in range(12):

            response = self.client.get(
                "/change-password"
            )

            self.assertEqual(
                response.status_code,
                200
            )

    def test_password_page_not_cached(self):

        self.restricted_login()

        response = self.client.get(
            "/change-password"
        )

        self.assertIn(
            "no-store",
            response.headers.get(
                "Cache-Control", ""
            )
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
