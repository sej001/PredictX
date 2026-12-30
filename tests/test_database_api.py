import unittest
from unittest.mock import patch

from web import create_app
from pathlib import Path
from tempfile import TemporaryDirectory
from web.extensions import db
from web.models import User


class TestDatabaseAPI(unittest.TestCase):

    def setUp(self):

        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "database-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
            "RATELIMIT_ENABLED": False,
            "DATASET_DB_PATH": Path(temporary.name) / "datasets.db"
        })

        self.addCleanup(self.cleanup_database)

        with self.app.app_context():

            db.create_all()

            user = User(
                full_name="Database Test",
                username="databasetest",
                email="database@example.test",
                role="admin",
                account_active=True,
                must_change_password=False
            )

            user.set_password("DatabaseTest123!")

            db.session.add(user)
            db.session.commit()

        self.client = self.app.test_client()

        response = self.client.post("/login", data={
            "username": "databasetest",
            "password": "DatabaseTest123!"
        })

        self.assertEqual(response.status_code, 302)

        self.base_url = "/api/machines/MACHINE-001"

        self.sample_reading = {
            "id": 61,
            "machine_id": "MACHINE-001",
            "failure_probability": 0.0013,
            "failure_prediction": 0,
            "anomaly_detected": 1,
            "source": "simulated"
        }

        self.sample_summary = {
            "machine_id": "MACHINE-001",
            "total_readings": 61,
            "normal_readings": 43,
            "flagged_readings": 18,
            "failure_readings": 16,
            "anomaly_readings": 5,
            "combined_readings": 3,
            "average_failure_score": 31.95,
            "maximum_failure_score": 99.95,
            "source": "simulated"
        }

    def cleanup_database(self):

        with self.app.app_context():

            db.session.remove()

            try:
                db.drop_all()
            finally:
                db.engine.dispose()

    @patch("web.routes.api.get_latest_reading")
    def test_latest_reading(self, mock_latest):

        mock_latest.return_value = self.sample_reading

        response = self.client.get(
            f"{self.base_url}/latest"
        )

        self.assertEqual(response.status_code, 200)

        result = response.get_json()

        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["id"], 61)

        mock_latest.assert_called_once_with(
            "MACHINE-001"
        )

    @patch("web.routes.api.get_latest_reading")
    def test_unknown_machine(self, mock_latest):

        mock_latest.return_value = None

        response = self.client.get(
            "/api/machines/UNKNOWN/latest"
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.get_json()["success"])

    @patch("web.routes.api.get_recent_readings")
    def test_machine_history(self, mock_history):

        mock_history.return_value = [
            {"id": 59},
            {"id": 60},
            {"id": 61}
        ]

        response = self.client.get(
            f"{self.base_url}/history?limit=3"
        )

        self.assertEqual(response.status_code, 200)

        result = response.get_json()

        self.assertTrue(result["success"])
        self.assertEqual(result["count"], 3)

        self.assertEqual(
            [row["id"] for row in result["data"]],
            [59, 60, 61]
        )

        mock_history.assert_called_once_with(
            machine_id="MACHINE-001",
            limit=3
        )

    @patch("web.routes.api.get_recent_readings")
    def test_default_history_limit(self, mock_history):

        mock_history.return_value = []

        response = self.client.get(
            f"{self.base_url}/history"
        )

        self.assertEqual(response.status_code, 200)

        mock_history.assert_called_once_with(
            machine_id="MACHINE-001",
            limit=20
        )

    def test_invalid_history_limits(self):

        for limit in ["0", "-1", "1001", "abc", "2.5"]:

            with self.subTest(limit=limit):

                response = self.client.get(
                    f"{self.base_url}/history?limit={limit}"
                )

                self.assertEqual(
                    response.status_code, 400
                )

                self.assertFalse(
                    response.get_json()["success"]
                )

    @patch("web.routes.api.get_machine_summary")
    def test_machine_summary(self, mock_summary):

        mock_summary.return_value = self.sample_summary

        response = self.client.get(
            f"{self.base_url}/summary"
        )

        self.assertEqual(response.status_code, 200)

        result = response.get_json()

        self.assertTrue(result["success"])

        self.assertEqual(
            result["data"],
            self.sample_summary
        )

    @patch("web.routes.api.get_recent_readings")
    def test_empty_history(self, mock_history):

        mock_history.return_value = []

        response = self.client.get(
            "/api/machines/UNKNOWN/history"
        )

        self.assertEqual(response.status_code, 200)

        result = response.get_json()

        self.assertEqual(result["count"], 0)
        self.assertEqual(result["data"], [])

    @patch("web.routes.api.get_latest_reading")
    def test_database_error(self, mock_latest):

        mock_latest.side_effect = RuntimeError(
            "Simulated database error"
        )

        with self.assertLogs(
            self.app.logger, level="ERROR"
        ):

            response = self.client.get(
                f"{self.base_url}/latest"
            )

        self.assertEqual(response.status_code, 500)

        self.assertEqual(
            response.get_json()["error"],
            "Could not retrieve machine reading."
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
