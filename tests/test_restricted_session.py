
import time
import unittest

from flask import session
from flask_login import current_user

from web import create_app
from web.extensions import db
from web.models import User

from web.services.user_management_service import (
    create_user,
    get_user_by_id
)

from web.services.restricted_session_service import (
    RESTRICTED_SESSION_KEY,
    RestrictedSessionError,
    initialize_restricted_session,
    has_restricted_session,
    clear_restricted_session,
    get_restricted_user,
)


class TestRestrictedSession(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "restricted-session-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "RATELIMIT_ENABLED": False,
            "WTF_CSRF_ENABLED": False,
        })

        self.addCleanup(self.cleanup_database)

        with self.app.app_context():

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

        self.client = self.app.test_client()

    def cleanup_database(self):

        with self.app.app_context():

            db.session.remove()

            try:
                db.drop_all()
            finally:
                db.engine.dispose()

    def create_restricted_session(self):

        with self.app.app_context():

            user = get_user_by_id(self.user_id)

            version = user.session_version

        with self.client.session_transaction() as data:

            data[RESTRICTED_SESSION_KEY] = {
                "user_id": self.user_id,
                "session_version": version,
                "created_at": time.time(),
            }

    # ======================================
    # SESSION INITIALIZATION
    # ======================================

    def test_initialize_restricted_session(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            self.assertTrue(
                has_restricted_session()
            )

            self.assertEqual(
                session[RESTRICTED_SESSION_KEY]["user_id"],
                self.user_id
            )

    def test_restricted_user_not_authenticated(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            self.assertFalse(
                current_user.is_authenticated
            )

    def test_password_not_stored_in_session(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            self.assertNotIn(
                self.temporary_password,
                str(dict(session))
            )

            self.assertNotIn(
                user.password_hash,
                str(dict(session))
            )

    def test_normal_account_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            user.must_change_password = False

            with self.assertRaises(RestrictedSessionError):

                initialize_restricted_session(user)

    def test_disabled_account_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            user.account_active = False

            with self.assertRaises(RestrictedSessionError):

                initialize_restricted_session(user)

    def test_expired_password_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            user.temporary_password_expires_at = None

            with self.assertRaises(RestrictedSessionError):

                initialize_restricted_session(user)

    # ======================================
    # SESSION VALIDATION
    # ======================================

    def test_valid_restricted_user(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            restricted_user = get_restricted_user()

            self.assertIsNotNone(restricted_user)

            self.assertEqual(
                restricted_user.id,
                self.user_id
            )

    def test_missing_session_rejected(self):

        with self.app.test_request_context():

            self.assertIsNone(
                get_restricted_user()
            )

    def test_malformed_session_rejected(self):

        with self.app.test_request_context():

            session[RESTRICTED_SESSION_KEY] = "invalid"

            self.assertIsNone(
                get_restricted_user()
            )

    def test_invalid_user_id_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            session[RESTRICTED_SESSION_KEY]["user_id"] = -1

            self.assertIsNone(
                get_restricted_user()
            )

    def test_nonexistent_user_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            session[RESTRICTED_SESSION_KEY]["user_id"] = 99999

            self.assertIsNone(
                get_restricted_user()
            )

    def test_session_version_mismatch_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            user.invalidate_sessions()

            self.assertIsNone(
                get_restricted_user()
            )

    def test_expired_session_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            session[RESTRICTED_SESSION_KEY]["created_at"] = (
                time.time() - 601
            )

            self.assertIsNone(
                get_restricted_user()
            )

    def test_future_timestamp_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            session[RESTRICTED_SESSION_KEY]["created_at"] = (
                time.time() + 60
            )

            self.assertIsNone(
                get_restricted_user()
            )

    def test_invalid_timestamp_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            session[RESTRICTED_SESSION_KEY]["created_at"] = (
                "invalid"
            )

            self.assertIsNone(
                get_restricted_user()
            )

    def test_disabled_user_session_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            user.account_active = False

            self.assertIsNone(
                get_restricted_user()
            )

    def test_completed_password_change_rejected(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            user.must_change_password = False

            self.assertIsNone(
                get_restricted_user()
            )

    def test_password_expiration_during_session(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            user.temporary_password_expires_at = None

            self.assertIsNone(
                get_restricted_user()
            )

    def test_clear_restricted_session(self):

        with self.app.test_request_context():

            user = get_user_by_id(self.user_id)

            initialize_restricted_session(user)

            clear_restricted_session()

            self.assertFalse(
                has_restricted_session()
            )

    # ======================================
    # ROUTE PROTECTION
    # ======================================

    
    def test_restricted_dashboard_blocked(self):

        self.create_restricted_session()

        response = self.client.get(
            "/dashboard"
        )

        self.assertEqual(
            response.status_code,
            302
        )

        self.assertTrue(
            response.location.endswith(
                "/change-password"
            )
        )


    def test_restricted_admin_page_blocked(self):

        self.create_restricted_session()

        response = self.client.get(
            "/dashboard/user-management"
        )

        self.assertEqual(response.status_code, 302)

    def test_restricted_latest_api_blocked(self):

        self.create_restricted_session()

        response = self.client.get(
            "/api/machines/MACHINE-001/latest"
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            response.get_json()["error"],
            "PASSWORD_CHANGE_REQUIRED"
        )

    def test_restricted_history_api_blocked(self):

        self.create_restricted_session()

        response = self.client.get(
            "/api/machines/MACHINE-001/history"
        )

        self.assertEqual(response.status_code, 403)

    def test_restricted_summary_api_blocked(self):

        self.create_restricted_session()

        response = self.client.get(
            "/api/machines/MACHINE-001/summary"
        )

        self.assertEqual(response.status_code, 403)

    def test_restricted_prediction_api_blocked(self):

        self.create_restricted_session()

        response = self.client.post(
            "/api/predict",
            json={}
        )

        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_latest_api_blocked(self):

        response = self.client.get(
            "/api/machines/MACHINE-001/latest"
        )

        self.assertEqual(response.status_code, 401)

    def test_unauthenticated_history_api_blocked(self):

        response = self.client.get(
            "/api/machines/MACHINE-001/history"
        )

        self.assertEqual(response.status_code, 401)

    def test_unauthenticated_summary_api_blocked(self):

        response = self.client.get(
            "/api/machines/MACHINE-001/summary"
        )

        self.assertEqual(response.status_code, 401)

    def test_unauthenticated_prediction_api_blocked(self):

        response = self.client.post(
            "/api/predict",
            json={}
        )

        self.assertEqual(response.status_code, 401)

    def test_health_endpoint_remains_public(self):

        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)

    def test_expired_session_cleared_by_request(self):

        self.create_restricted_session()

        with self.client.session_transaction() as data:

            restricted = data[RESTRICTED_SESSION_KEY]

            restricted["created_at"] = time.time() - 601

            data[RESTRICTED_SESSION_KEY] = restricted

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)

        with self.client.session_transaction() as data:

            self.assertNotIn(
                RESTRICTED_SESSION_KEY,
                data
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
