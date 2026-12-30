
import re
import time
import unittest

from datetime import timedelta
from unittest.mock import patch

from web import create_app
from web.extensions import db, limiter
from web.models import User


class TestSessionSecurity(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "predictx-session-testing-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "WTF_CSRF_TIME_LIMIT": 3600,
            "SESSION_IDLE_TIMEOUT": timedelta(minutes=30),
            "SESSION_ABSOLUTE_TIMEOUT": timedelta(hours=8),
            "SESSION_COOKIE_SECURE": False,
            "RATELIMIT_ENABLED": True,
            "RATELIMIT_STORAGE_URI": "memory://"
        })

        self.addCleanup(self.cleanup_database)

        self.password = "PredictX-Test-2026!"

        with self.app.app_context():

            limiter.reset()

            db.create_all()

            user = User(
                full_name="Test Administrator",
                username="testadmin",
                email="admin@example.com",
                role="admin",
                account_active=True,
                must_change_password=False
            )

            user.set_password(self.password)

            db.session.add(user)
            db.session.commit()

            self.user_id = user.id

        self.client = self.app.test_client()


    def cleanup_database(self):

        with self.app.app_context():

            try:

                limiter.reset()
                db.session.remove()
                db.drop_all()

            finally:

                db.engine.dispose()


    # ==========================================
    # TEST HELPERS
    # ==========================================

    def get_csrf_token(self, path="/login", client=None):

        if client is None:
            client = self.client

        response = client.get(path)

        self.assertEqual(response.status_code, 200)

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            response.get_data(as_text=True)
        )

        self.assertIsNotNone(
            match,
            "CSRF token not found."
        )

        return match.group(1)


    def login(
        self,
        username="testadmin",
        password=None,
        client=None,
        environ=None
    ):

        if client is None:
            client = self.client

        if password is None:
            password = self.password

        token = self.get_csrf_token(client=client)

        return client.post(
            "/login",
            data={
                "username": username,
                "password": password,
                "csrf_token": token
            },
            environ_overrides=environ or {},
            follow_redirects=False
        )


    def assert_login_successful(self):

        response = self.login()

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.location.endswith("/dashboard")
        )


    def assert_session_expired(self, message):

        response = self.client.get(
            "/dashboard",
            follow_redirects=True
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            message.encode(),
            response.data
        )

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)


    # ==========================================
    # SESSION INITIALIZATION
    # ==========================================

    def test_session_timestamps_initialized(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            self.assertIn("login_time", sess)
            self.assertIn("last_activity", sess)

            self.assertGreater(sess["login_time"], 0)

            self.assertGreaterEqual(
                sess["last_activity"],
                sess["login_time"]
            )


    def test_session_version_initialized(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            self.assertEqual(
                sess["session_version"], 1
            )


    def test_session_is_not_permanent(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            self.assertFalse(sess.permanent)


    # ==========================================
    # INACTIVITY TIMEOUT
    # ==========================================

    def test_active_session_allowed(self):

        self.assert_login_successful()

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)


    def test_activity_timestamp_updated(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            previous = sess["last_activity"]

        with patch(
            "web.services.session_service.time.time",
            return_value=previous + 10
        ):

            response = self.client.get("/dashboard")

            self.assertEqual(response.status_code, 200)

            with self.client.session_transaction() as sess:

                self.assertGreater(
                    sess["last_activity"], previous
                )


    def test_inactive_session_expired(self):

        self.assert_login_successful()

        now = time.time()

        with self.client.session_transaction() as sess:

            sess["login_time"] = now - 3600
            sess["last_activity"] = now - 1801

        self.assert_session_expired(
            "Your session expired due to inactivity."
        )


    # ==========================================
    # ABSOLUTE SESSION TIMEOUT
    # ==========================================

    def test_absolute_session_expired(self):

        self.assert_login_successful()

        now = time.time()

        with self.client.session_transaction() as sess:

            sess["login_time"] = now - 28801
            sess["last_activity"] = now - 10

        self.assert_session_expired(
            "Your maximum session lifetime has expired."
        )


    def test_original_login_time_preserved(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            original_login = sess["login_time"]

        self.client.get("/dashboard")
        self.client.get("/dashboard")

        with self.client.session_transaction() as sess:

            self.assertEqual(
                sess["login_time"],
                original_login
            )


    # ==========================================
    # INVALID SESSION DATA
    # ==========================================

    def test_missing_timestamp_rejected(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            sess.pop("last_activity", None)

        self.assert_session_expired(
            "Your session is invalid."
        )


    def test_invalid_timestamp_rejected(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            sess["last_activity"] = "invalid"

        self.assert_session_expired(
            "Your session is invalid."
        )


    def test_future_timestamp_rejected(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            sess["last_activity"] = time.time() + 3600

        self.assert_session_expired(
            "Your session is invalid."
        )


    # ==========================================
    # SESSION INVALIDATION
    # ==========================================

    def test_revoked_session_rejected(self):

        self.assert_login_successful()

        with self.app.app_context():

            user = db.session.get(User, self.user_id)

            user.invalidate_sessions()
            db.session.commit()

            self.assertEqual(user.session_version, 2)

        self.assert_session_expired(
            "Your session has been revoked."
        )


    def test_missing_session_version_rejected(self):

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            sess.pop("session_version", None)

        self.assert_session_expired(
            "Your session has been revoked."
        )


    def test_password_change_revokes_session(self):

        self.assert_login_successful()

        with self.app.app_context():

            user = db.session.get(User, self.user_id)

            user.set_password("New-PredictX-2026!")
            db.session.commit()

            self.assertEqual(user.session_version, 2)

        self.assert_session_expired(
            "Your session has been revoked."
        )


    def test_new_session_after_revocation(self):

        self.assert_login_successful()

        with self.app.app_context():

            user = db.session.get(User, self.user_id)

            user.invalidate_sessions()
            db.session.commit()

        self.assert_session_expired(
            "Your session has been revoked."
        )

        self.assert_login_successful()

        with self.client.session_transaction() as sess:

            self.assertEqual(
                sess["session_version"], 2
            )


    def test_multiple_sessions_revoked(self):

        self.assert_login_successful()

        second_client = self.app.test_client()

        response = self.login(client=second_client)

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():

            user = db.session.get(User, self.user_id)

            user.invalidate_sessions()
            db.session.commit()

        first = self.client.get("/dashboard")
        second = second_client.get("/dashboard")

        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)

        self.assertIn("/login", first.location)
        self.assertIn("/login", second.location)


    # ==========================================
    # LOGIN RATE LIMITING
    # ==========================================

    def test_five_failed_attempts_allowed(self):

        for _ in range(5):

            response = self.login(
                password="IncorrectPassword!"
            )

            self.assertEqual(response.status_code, 401)


    def test_sixth_failed_attempt_blocked(self):

        for _ in range(5):

            response = self.login(
                password="IncorrectPassword!"
            )

            self.assertEqual(response.status_code, 401)

        response = self.login(
            password="IncorrectPassword!"
        )

        self.assertEqual(response.status_code, 429)

        self.assertIn(
            b"Too many login attempts",
            response.data
        )


    def test_correct_password_blocked_during_limit(self):

        for _ in range(5):

            response = self.login(
                password="IncorrectPassword!"
            )

            self.assertEqual(response.status_code, 401)

        response = self.login()

        self.assertEqual(response.status_code, 429)


    def test_login_page_not_rate_limited(self):

        for _ in range(10):

            response = self.client.get("/login")

            self.assertEqual(response.status_code, 200)


    def test_ip_limit_across_usernames(self):

        for index in range(5):

            response = self.login(
                username=f"unknown{index}",
                password="IncorrectPassword!"
            )

            self.assertEqual(response.status_code, 401)

        response = self.login()

        self.assertEqual(response.status_code, 429)


    def test_username_limit_across_ips(self):

        for index in range(5):

            response = self.login(
                password="IncorrectPassword!",
                environ={
                    "REMOTE_ADDR": f"192.0.2.{index + 1}"
                }
            )

            self.assertEqual(response.status_code, 401)

        response = self.login(
            environ={"REMOTE_ADDR": "192.0.2.10"}
        )

        self.assertEqual(response.status_code, 429)


    def test_login_after_limiter_reset(self):

        for _ in range(5):

            response = self.login(
                password="IncorrectPassword!"
            )

            self.assertEqual(response.status_code, 401)

        response = self.login()

        self.assertEqual(response.status_code, 429)

        with self.app.app_context():

            limiter.reset()

        self.assert_login_successful()


if __name__ == "__main__":

    unittest.main(verbosity=2)
