
import re
import unittest

from web import create_app
from web.extensions import db
from web.models import User


# ==========================================
# ROUTE CONFIGURATION
# ==========================================

WORKER_ROUTES = [
    "/dashboard",
    "/dashboard/live-monitoring",
    "/dashboard/control-center",
    "/dashboard/alert-center",
    "/dashboard/historical-analytics",
    "/dashboard/ai-explainability",
    "/dashboard/personal-settings",
]

ADMIN_ONLY_ROUTES = [
    "/dashboard/user-management",
    "/dashboard/activity-logs",
    "/dashboard/system-settings",
    "/dashboard/dataset-management",
]

ALL_ROUTES = WORKER_ROUTES + ADMIN_ONLY_ROUTES

TEST_PASSWORD = "PredictX-Integration-Test-2026!"


# ==========================================
# INTEGRATION TEST CLASS
# ==========================================

class TestAuthorizationIntegration(unittest.TestCase):

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "authorization-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "RATELIMIT_ENABLED": False,
        })

        self.addCleanup(self.cleanup_database)

        with self.app.app_context():

            db.create_all()

            admin = User(
                full_name="Integration Admin",
                username="integrationadmin",
                email="admin@example.com",
                role="admin",
                account_active=True,
                must_change_password=False,
                theme="dark",
                language="en",
            )

            worker = User(
                full_name="Integration Worker",
                username="integrationworker",
                email="worker@example.com",
                role="worker",
                account_active=True,
                must_change_password=False,
                theme="dark",
                language="en",
            )

            admin.set_password(TEST_PASSWORD)
            worker.set_password(TEST_PASSWORD)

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

    # ======================================
    # AUTHENTICATION HELPERS
    # ======================================

    def get_csrf_token(self, response):

        html = response.get_data(as_text=True)

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            html
        )

        self.assertIsNotNone(
            match,
            "CSRF token was not found."
        )

        return match.group(1)

    def login(self, username):

        response = self.client.get("/login")

        csrf_token = self.get_csrf_token(response)

        response = self.client.post(
            "/login",
            data={
                "username": username,
                "password": TEST_PASSWORD,
                "csrf_token": csrf_token,
            },
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.headers["Location"].endswith(
                "/dashboard"
            )
        )

        return response

    def login_admin(self):

        return self.login("integrationadmin")

    def login_worker(self):

        return self.login("integrationworker")

    def get_sidebar(self):

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)

        html = response.get_data(as_text=True)

        match = re.search(
            r'<nav\b[^>]*id="sidebarNavigation"'
            r'[^>]*>(.*?)</nav>',
            html,
            flags=re.DOTALL,
        )

        self.assertIsNotNone(
            match,
            "Dashboard sidebar was not found."
        )

        return match.group(1)

    # ======================================
    # SIDEBAR RENDERING TESTS
    # ======================================

    def test_admin_sidebar_has_eleven_options(self):

        self.login_admin()

        sidebar = self.get_sidebar()

        links = re.findall(
            r'data-nav-id="[^"]+"',
            sidebar
        )

        self.assertEqual(len(links), 11)

    def test_worker_sidebar_has_seven_options(self):

        self.login_worker()

        sidebar = self.get_sidebar()

        links = re.findall(
            r'data-nav-id="[^"]+"',
            sidebar
        )

        self.assertEqual(len(links), 7)

    def test_admin_sidebar_contains_administration(self):

        self.login_admin()

        sidebar = self.get_sidebar()

        self.assertIn("Administration", sidebar)
        self.assertIn("User Management", sidebar)
        self.assertIn("Activity Logs", sidebar)
        self.assertIn("System Settings", sidebar)
        self.assertIn("Dataset Management", sidebar)

    def test_worker_sidebar_hides_administration(self):

        self.login_worker()

        sidebar = self.get_sidebar()

        self.assertNotIn("Administration", sidebar)
        self.assertNotIn("User Management", sidebar)
        self.assertNotIn("Activity Logs", sidebar)
        self.assertNotIn("System Settings", sidebar)
        self.assertNotIn("Dataset Management", sidebar)

        self.assertIn("Control Center", sidebar)
        self.assertIn("Personal Settings", sidebar)

    # ======================================
    # SESSION AND PERMISSION SECURITY
    # ======================================

    def test_worker_remains_logged_in_after_403(self):

        self.login_worker()

        response = self.client.get(
            "/dashboard/user-management"
        )

        self.assertEqual(response.status_code, 403)

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "Integration Worker",
            response.get_data(as_text=True)
        )

    def test_disabled_worker_loses_access(self):

        self.login_worker()

        with self.app.app_context():

            worker = db.session.get(
                User,
                self.worker_id
            )

            worker.account_active = False
            worker.invalidate_sessions()

            db.session.commit()

        response = self.client.get(
            "/dashboard",
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 302)

        self.assertIn(
            "/login",
            response.headers["Location"]
        )

    def test_demoted_admin_loses_admin_access(self):

        self.login_admin()

        with self.app.app_context():

            admin = db.session.get(
                User,
                self.admin_id
            )

            admin.role = "worker"

            db.session.commit()

        response = self.client.get(
            "/dashboard/user-management"
        )

        self.assertEqual(response.status_code, 403)

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)

        sidebar = self.get_sidebar()

        self.assertNotIn("Administration", sidebar)

    def test_revoked_session_loses_access(self):

        self.login_worker()

        with self.app.app_context():

            worker = db.session.get(
                User,
                self.worker_id
            )

            worker.invalidate_sessions()

            db.session.commit()

        response = self.client.get(
            "/dashboard",
            follow_redirects=False,
        )

        self.assertEqual(response.status_code, 302)

        self.assertIn(
            "/login",
            response.headers["Location"]
        )


# ==========================================
# AUTOMATED ROUTE TEST GENERATION
# ==========================================

def create_route_test(role, route, expected_status):

    def test(self):

        if role == "admin":

            self.login_admin()

        elif role == "worker":

            self.login_worker()

        response = self.client.get(
            route,
            follow_redirects=False,
        )

        self.assertEqual(
            response.status_code,
            expected_status,
            f"{role} accessing {route}"
        )

        if expected_status == 302:

            self.assertIn(
                "/login",
                response.headers["Location"]
            )

        elif expected_status == 403:

            self.assertIn(
                "access denied",
                response.get_data(as_text=True).lower()
            )

    return test


def register_route_tests():

    configurations = [
        ("admin", ALL_ROUTES, 200),
        ("worker", WORKER_ROUTES, 200),
        ("worker", ADMIN_ONLY_ROUTES, 403),
        ("guest", ALL_ROUTES, 302),
    ]

    for role, routes, status in configurations:

        for route in routes:

            route_name = (
                route.strip("/")
                .replace("/", "_")
                .replace("-", "_")
            )

            test_name = (
                f"test_{role}_{route_name}_{status}"
            )

            setattr(
                TestAuthorizationIntegration,
                test_name,
                create_route_test(
                    role,
                    route,
                    status
                ),
            )


register_route_tests()


if __name__ == "__main__":

    unittest.main(verbosity=2)
