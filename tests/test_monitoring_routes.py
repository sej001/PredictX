import re
import time
import unittest

from unittest.mock import patch

from web import create_app
from web.extensions import db
from web.models import User

from src.monitoring.monitoring_controller import (
    MonitoringController
)


class TestMonitoringRoutes(unittest.TestCase):

    def setUp(self):

        self.settings = {
            "simulation_mode": "random",
            "monitoring_interval": 30,
            "language": "en",
            "machine_id": "MACHINE-001",
            "auto_refresh": True,
        }

        self.controller = MonitoringController(
            prepare=lambda mode: None,
            predict=lambda mode: {
                "timestamp": "2026-01-01T00:00:00+00:00"
            },
            save=lambda result: None,
        )

        self.addCleanup(self.cleanup_controller)

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "monitoring-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "RATELIMIT_ENABLED": False,
            "MONITORING_CONTROLLER": self.controller,
        })

        self.addCleanup(self.cleanup_database)

        with self.app.app_context():

            db.create_all()

            for role in ("admin", "worker"):

                user = User(
                    username=f"monitoring{role}",
                    full_name=f"Monitoring {role}",
                    email=f"{role}@example.test",
                    role=role,
                    account_active=True,
                    must_change_password=False,
                )

                user.set_password("MonitoringTest123!")

                db.session.add(user)

            db.session.commit()

        self.registry = self.start_patch(
            "web.routes.monitoring.get_registry"
        ).return_value

        self.registry.get_active_dataset.return_value = {
            "id": "test-dataset",
            "filename": "test.csv",
            "supported_modes": ["random", "high_torque"],
        }

        self.start_patch(
            "web.routes.monitoring.load_settings",
            side_effect=lambda: self.settings.copy()
        )

        self.start_patch(
            "web.routes.monitoring.save_settings",
            side_effect=self.save_settings
        )

        self.client = self.app.test_client()

        self.url = "/api/monitoring"

    def start_patch(self, target, **kwargs):

        patcher = patch(target, **kwargs)

        self.addCleanup(patcher.stop)

        return patcher.start()

    def save_settings(self, settings):

        self.settings = settings.copy()

        return self.settings.copy()

    def cleanup_database(self):

        with self.app.app_context():

            db.session.remove()

            try:

                db.drop_all()

            finally:

                db.engine.dispose()

    def cleanup_controller(self):

        self.controller.stop()

        deadline = time.monotonic() + 3

        while self.controller.get_status()["status"] not in (
            "stopped", "error"
        ):

            if time.monotonic() >= deadline:

                self.fail("Monitoring thread did not stop.")

            time.sleep(0.01)

    def token(self, response):

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            response.get_data(as_text=True)
        )

        self.assertIsNotNone(match)

        return match.group(1)

    def login(self, role="admin"):

        response = self.client.post("/login", data={
            "username": f"monitoring{role}",
            "password": "MonitoringTest123!",
            "csrf_token": self.token(
                self.client.get("/login")
            ),
        })

        self.assertEqual(response.status_code, 302)

        self.headers = {
            "X-CSRFToken": self.token(
                self.client.get("/dashboard")
            )
        }

    def start(self, **kwargs):

        return self.client.post(
            self.url + "/start",
            headers=self.headers,
            **kwargs
        )

    def stop(self):

        return self.client.post(
            self.url + "/stop",
            headers=self.headers
        )

    def configure(self, mode="high_torque", interval=10):

        return self.client.put(
            self.url + "/configuration",
            headers=self.headers,
            json={
                "simulation_mode": mode,
                "monitoring_interval": interval,
            },
        )

    # ==========================================
    # AUTHORIZATION TESTS
    # ==========================================

    def test_guest_denied(self):

        for endpoint in ("/status", "/configuration"):

            self.assertEqual(
                self.client.get(
                    self.url + endpoint
                ).status_code,
                401
            )

        token = self.token(self.client.get("/login"))

        for endpoint in ("/start", "/stop"):

            self.assertEqual(
                self.client.post(
                    self.url + endpoint,
                    headers={"X-CSRFToken": token}
                ).status_code,
                401
            )

    def test_worker_can_view_start_and_stop(self):

        self.login("worker")

        response = self.client.get(
            self.url + "/status"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "no-store",
            response.headers["Cache-Control"]
        )

        self.assertEqual(
            self.client.get(
                self.url + "/configuration"
            ).status_code,
            200
        )

        result = self.start()

        self.assertEqual(result.status_code, 202)

        self.assertEqual(
            result.get_json()["data"]["interval"],
            30
        )

        self.assertEqual(
            self.stop().status_code,
            202
        )

    def test_admin_can_start_and_stop(self):

        self.login()

        self.assertEqual(self.start().status_code, 202)

        self.assertEqual(self.stop().status_code, 202)

    def test_admin_can_configure(self):

        self.login()

        self.assertEqual(
            self.configure().status_code,
            200
        )

        self.assertEqual(
            self.settings["simulation_mode"],
            "high_torque"
        )

        self.assertEqual(
            self.settings["monitoring_interval"],
            10
        )

        self.assertEqual(
            self.settings["language"],
            "en"
        )

        self.assertTrue(self.settings["auto_refresh"])

    def test_worker_cannot_configure(self):

        self.login("worker")

        self.assertEqual(
            self.configure().status_code,
            403
        )

        self.assertEqual(
            self.settings["monitoring_interval"],
            30
        )

    def test_start_cannot_override_configuration(self):

        self.login("worker")

        self.assertEqual(
            self.start(json={
                "monitoring_interval": 10
            }).status_code,
            400
        )

        self.assertEqual(
            self.client.post(
                self.url + "/start?monitoring_interval=10",
                headers=self.headers
            ).status_code,
            400
        )

        self.assertEqual(
            self.controller.get_status()["status"],
            "stopped"
        )

    # ==========================================
    # MONITORING SAFETY TESTS
    # ==========================================

    def test_duplicate_start(self):

        self.login()

        self.assertEqual(self.start().status_code, 202)

        self.assertEqual(self.start().status_code, 409)

    def test_configuration_locked_while_running(self):

        self.login()

        self.assertEqual(self.start().status_code, 202)

        self.assertEqual(
            self.configure().status_code,
            409
        )

    def test_invalid_configuration(self):

        self.login()

        self.assertEqual(
            self.configure(interval=True).status_code,
            400
        )

        self.assertEqual(
            self.configure(interval=1).status_code,
            400
        )

        self.assertEqual(
            self.configure(mode="invalid").status_code,
            400
        )

    def test_unsupported_mode(self):

        self.login()

        self.assertEqual(
            self.configure(mode="failure").status_code,
            400
        )

        self.settings["simulation_mode"] = "failure"

        self.assertEqual(
            self.start().status_code,
            400
        )

    def test_stop_while_stopped(self):

        self.login()

        self.assertEqual(self.stop().status_code, 409)

    def test_csrf_required(self):

        self.login()

        self.assertEqual(
            self.client.post(
                self.url + "/start"
            ).status_code,
            400
        )

        self.assertEqual(
            self.client.post(
                self.url + "/stop"
            ).status_code,
            400
        )

        self.assertEqual(
            self.client.put(
                self.url + "/configuration",
                json={
                    "simulation_mode": "random",
                    "monitoring_interval": 30,
                }
            ).status_code,
            400
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)