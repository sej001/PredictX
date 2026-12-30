import re
import unittest

from web import create_app
from web.extensions import db, limiter
from web.models import User


class TestAuthRoutes(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "predictx-testing-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True
        })
        with self.app.app_context():

            limiter.reset()
        self.addCleanup(self.cleanup_database)
        self.password = "PredictX-Test-2026!"

        with self.app.app_context():
            db.create_all()
            admin = User(
                full_name="Test Administrator",
                username="testadmin",
                email="admin@example.com",
                role="admin",
                account_active=True,
                must_change_password=False
            )
            admin.set_password(self.password)
            worker = User(
                full_name="Test Worker",
                username="testworker",
                email="worker@example.com",
                role="worker",
                account_active=True,
                must_change_password=True
            )
            worker.set_temporary_password(self.password)
            db.session.add_all([admin, worker])
            db.session.commit()
            self.admin_id = admin.id
            self.worker_id = worker.id

        self.client = self.app.test_client()

    def cleanup_database(self):
        with self.app.app_context():
            db.session.remove()
            try:
                db.drop_all()
            finally:
                db.engine.dispose()


    # ==========================================
    # TEST HELPERS
    # ==========================================

    def get_csrf_token(self, path="/login"):

        response = self.client.get(path)

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            html
        )

        self.assertIsNotNone(
            match,
            "CSRF token not found."
        )

        return match.group(1)


    def login(self, username="testadmin", password=None):

        if password is None:
            password = self.password

        token = self.get_csrf_token()

        return self.client.post(
            "/login",
            data={
                "username": username,
                "password": password,
                "csrf_token": token
            },
            follow_redirects=False
        )


    # ==========================================
    # LOGIN TESTS
    # ==========================================

    def test_login_page(self):

        response = self.client.get("/login")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"PredictX", response.data)
        self.assertIn(b"csrf_token", response.data)


    def test_successful_login(self):

        response = self.login()

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.location.endswith("/dashboard")
        )


    def test_invalid_password(self):

        response = self.login(
            password="IncorrectPassword!"
        )

        self.assertEqual(response.status_code, 401)

        self.assertIn(
            b"Invalid username or password.",
            response.data
        )


    def test_unknown_username(self):

        response = self.login(
            username="unknownuser"
        )

        self.assertEqual(response.status_code, 401)


    def test_disabled_account(self):

        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            admin.account_active = False
            db.session.commit()

        response = self.login()

        self.assertEqual(response.status_code, 401)


    
    def test_password_change_required(self):

        response = self.login(
            username="testworker"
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

        with self.client.session_transaction() as data:

            self.assertIn(
                "restricted_auth",
                data
            )

            self.assertNotIn(
                "_user_id",
                data
            )



    def test_login_without_csrf(self):

        response = self.client.post(
            "/login",
            data={
                "username": "testadmin",
                "password": self.password
            }
        )

        self.assertEqual(response.status_code, 400)


    def test_invalid_csrf_token(self):

        response = self.client.post(
            "/login",
            data={
                "username": "testadmin",
                "password": self.password,
                "csrf_token": "invalid-token"
            }
        )

        self.assertEqual(response.status_code, 400)


    # ==========================================
    # DASHBOARD TESTS
    # ==========================================

    def test_unauthenticated_dashboard(self):

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)


    def test_authenticated_dashboard(self):

        self.login()

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            b"Test Administrator",
            response.data
        )


    def test_session_persistence(self):

        self.login()

        first = self.client.get("/dashboard")
        second = self.client.get("/dashboard")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)


    def test_authenticated_login_redirect(self):

        self.login()

        response = self.client.get("/login")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.location.endswith("/dashboard")
        )


    # ==========================================
    # LOGOUT TESTS
    # ==========================================

    def test_successful_logout(self):

        self.login()

        token = self.get_csrf_token("/dashboard")

        response = self.client.post(
            "/logout",
            data={"csrf_token": token}
        )

        self.assertEqual(response.status_code, 302, response.get_data(as_text=True))
        self.assertTrue(
            response.location.endswith("/login")
        )


    def test_dashboard_after_logout(self):

        self.login()

        token = self.get_csrf_token("/dashboard")

        logout_response = self.client.post(
            "/logout",
            data={"csrf_token": token}
        )
        self.assertEqual(
            logout_response.status_code, 302,
            logout_response.get_data(as_text=True)
        )

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)


    def test_logout_get_not_allowed(self):

        response = self.client.get("/logout")

        self.assertEqual(response.status_code, 405)


    def test_logout_without_csrf(self):

        self.login()

        response = self.client.post("/logout")

        self.assertEqual(response.status_code, 400)


    # ==========================================
    # DATABASE TESTS
    # ==========================================

    def test_last_login_updated(self):

        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            self.assertIsNone(admin.last_login)

        response = self.login()
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            self.assertIsNotNone(admin.last_login)


if __name__ == "__main__":
    unittest.main(verbosity=2)