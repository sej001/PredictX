import unittest
from unittest.mock import patch

import pandas as pd

from web.services.database_service import (
    load_machine_history,
    serialize_readings,
    get_latest_reading,
    get_recent_readings,
    get_machine_summary
)


class TestDatabaseService(unittest.TestCase):

    def setUp(self):

        self.sample_data = pd.DataFrame({
            "id": [1, 2, 3, 4],
            "machine_id": [
                "MACHINE-001",
                "MACHINE-001",
                "MACHINE-001",
                "MACHINE-002"
            ],
            "timestamp": pd.to_datetime([
                "2026-12-07 10:00:00",
                "2026-12-07 10:01:00",
                "2026-12-07 10:02:00",
                "2026-12-07 10:03:00"
            ], utc=True),
            "failure_probability": [
                0.01, 0.95, 0.10, 0.20
            ],
            "failure_prediction": [0, 1, 0, 0],
            "anomaly_detected": [0, 1, 1, 0],
            "source": ["simulated"] * 4
        })

        self.patcher = patch(
            "web.services.database_service.get_machine_history",
            return_value=self.sample_data.copy()
        )

        self.mock_history = self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_load_all_readings(self):

        result = load_machine_history()

        self.assertEqual(len(result), 4)

    def test_machine_filter(self):

        result = load_machine_history("MACHINE-001")

        self.assertEqual(len(result), 3)

        self.assertTrue(
            (result["machine_id"] == "MACHINE-001").all()
        )

    def test_chronological_sorting(self):

        self.mock_history.return_value = (
            self.sample_data.iloc[::-1].copy()
        )

        result = load_machine_history()

        self.assertEqual(
            result["id"].tolist(), [1, 2, 3, 4]
        )

    def test_serialization(self):

        result = serialize_readings(self.sample_data)

        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 4)
        self.assertIsInstance(result[0]["timestamp"], str)

    def test_latest_reading(self):

        result = get_latest_reading("MACHINE-001")

        self.assertEqual(result["id"], 3)

    def test_recent_readings(self):

        result = get_recent_readings(
            "MACHINE-001", limit=2
        )

        self.assertEqual(
            [reading["id"] for reading in result],
            [2, 3]
        )

    def test_invalid_limits(self):

        for limit in [0, -1, 1001, True, 2.5, "10"]:

            with self.subTest(limit=limit):

                with self.assertRaises(ValueError):
                    get_recent_readings(limit=limit)

    def test_machine_summary(self):

        result = get_machine_summary("MACHINE-001")

        self.assertEqual(result["total_readings"], 3)
        self.assertEqual(result["normal_readings"], 1)
        self.assertEqual(result["flagged_readings"], 2)
        self.assertEqual(result["failure_readings"], 1)
        self.assertEqual(result["anomaly_readings"], 2)
        self.assertEqual(result["combined_readings"], 1)

        self.assertAlmostEqual(
            result["average_failure_score"], 35.33,
            places=2
        )

        self.assertEqual(
            result["maximum_failure_score"], 95.0
        )

    def test_unknown_machine_latest(self):

        result = get_latest_reading("UNKNOWN")

        self.assertIsNone(result)

    def test_unknown_machine_recent(self):

        result = get_recent_readings("UNKNOWN")

        self.assertEqual(result, [])

    def test_unknown_machine_summary(self):

        result = get_machine_summary("UNKNOWN")

        self.assertEqual(result["total_readings"], 0)
        self.assertEqual(result["normal_readings"], 0)
        self.assertEqual(result["flagged_readings"], 0)
        self.assertIsNone(result["average_failure_score"])
        self.assertIsNone(result["maximum_failure_score"])

    def test_limit_exceeds_available_readings(self):

        result = get_recent_readings(
            "MACHINE-001", limit=100
        )

        self.assertEqual(len(result), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)