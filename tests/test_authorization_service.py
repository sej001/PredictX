
import unittest

from unittest.mock import patch
from types import SimpleNamespace

from flask import Flask

from web.services.authorization_service import (
    permission_required,
    admin_required
)


class TestAuthorizationService(unittest.TestCase):

    def setUp(self):

        self.app = Flask(__name__)

        self.app.config.update(
            TESTING=True,
            SECRET_KEY="authorization-test-only"
        )

        @self.app.get("/api/test/dashboard")
        @permission_required("dashboard.view")
        def dashboard():

            return {"success": True}


        @self.app.post("/api/test/monitoring/start")
        @permission_required("monitoring.start")
        def start_monitoring():

            return {"success": True}


        @self.app.post("/api/test/monitoring/stop")
        @permission_required("monitoring.stop")
        def stop_monitoring():

            return {"success": True}


        @self.app.post("/api/test/monitoring/configure")
        @permission_required("monitoring.configure")
        def configure_monitoring():

            return {"success": True}


        @self.app.get("/api/test/admin")
        @admin_required
        def admin_panel():

            return {"success": True}


        @self.app.get("/api/test/unknown")
        @permission_required("unknown.permission")
        def unknown_permission():

            return {"success": True}


        self.client = self.app.test_client()


    def make_user(
        self,
        role="worker",
        authenticated=True,
        active=True,
        must_change_password=False
    ):

        return SimpleNamespace(
            role=role,
            is_authenticated=authenticated,
            is_active=active,
            must_change_password=must_change_password
        )


    def request_as(
        self,
        user,
        path,
        method="GET"
    ):

        with patch(
            "web.services.authorization_service.current_user",
            user
        ):

            return self.client.open(
                path,
                method=method
            )


    # ======================================
    # SHARED PERMISSIONS
    # ======================================

    def test_admin_dashboard_access(self):

        response = self.request_as(
            self.make_user(role="admin"),
            "/api/test/dashboard"
        )

        self.assertEqual(response.status_code, 200)


    def test_worker_dashboard_access(self):

        response = self.request_as(
            self.make_user(role="worker"),
            "/api/test/dashboard"
        )

        self.assertEqual(response.status_code, 200)


    def test_worker_can_start_monitoring(self):

        response = self.request_as(
            self.make_user(),
            "/api/test/monitoring/start",
            method="POST"
        )

        self.assertEqual(response.status_code, 200)


    def test_worker_can_stop_monitoring(self):

        response = self.request_as(
            self.make_user(),
            "/api/test/monitoring/stop",
            method="POST"
        )

        self.assertEqual(response.status_code, 200)


    # ======================================
    # ADMINISTRATOR RESTRICTIONS
    # ======================================

    def test_admin_can_configure_monitoring(self):

        response = self.request_as(
            self.make_user(role="admin"),
            "/api/test/monitoring/configure",
            method="POST"
        )

        self.assertEqual(response.status_code, 200)


    def test_worker_cannot_configure_monitoring(self):

        response = self.request_as(
            self.make_user(),
            "/api/test/monitoring/configure",
            method="POST"
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            response.get_json()["error"],
            "ACCESS_DENIED"
        )


    def test_admin_panel_allowed(self):

        response = self.request_as(
            self.make_user(role="admin"),
            "/api/test/admin"
        )

        self.assertEqual(response.status_code, 200)


    def test_worker_admin_panel_denied(self):

        response = self.request_as(
            self.make_user(),
            "/api/test/admin"
        )

        self.assertEqual(response.status_code, 403)


    # ======================================
    # SECURITY EDGE CASES
    # ======================================

    def test_unauthenticated_user_denied(self):

        response = self.request_as(
            self.make_user(authenticated=False),
            "/api/test/dashboard"
        )

        self.assertEqual(response.status_code, 401)

        self.assertEqual(
            response.get_json()["error"],
            "AUTHENTICATION_REQUIRED"
        )


    def test_inactive_user_denied(self):

        response = self.request_as(
            self.make_user(active=False),
            "/api/test/dashboard"
        )

        self.assertEqual(response.status_code, 403)


    def test_password_change_required_denied(self):

        response = self.request_as(
            self.make_user(must_change_password=True),
            "/api/test/dashboard"
        )

        self.assertEqual(response.status_code, 403)


    def test_unknown_role_denied(self):

        response = self.request_as(
            self.make_user(role="unknown"),
            "/api/test/dashboard"
        )

        self.assertEqual(response.status_code, 403)


    def test_unknown_permission_denied(self):

        response = self.request_as(
            self.make_user(role="admin"),
            "/api/test/unknown"
        )

        self.assertEqual(response.status_code, 403)


    def test_inactive_admin_denied(self):

        response = self.request_as(
            self.make_user(
                role="admin",
                active=False
            ),
            "/api/test/admin"
        )

        self.assertEqual(response.status_code, 403)


    def test_admin_password_change_required_denied(self):

        response = self.request_as(
            self.make_user(
                role="admin",
                must_change_password=True
            ),
            "/api/test/admin"
        )

        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":

    unittest.main(verbosity=2)
