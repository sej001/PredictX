import unittest

from web.services.ml_service import (
    validate_machine_data,
    get_machine_prediction
)


class TestMLService(unittest.TestCase):

    def setUp(self):

        self.valid_data = {
            "Type": "L",
            "Air temperature [K]": 298.9,
            "Process temperature [K]": 310.2,
            "Rotational speed [rpm]": 2737,
            "Torque [Nm]": 8.8,
            "Tool wear [min]": 142
        }

    def test_valid_machine_data(self):

        result = validate_machine_data(self.valid_data)

        self.assertEqual(result, self.valid_data)

    def test_missing_feature(self):

        data = self.valid_data.copy()
        del data["Torque [Nm]"]

        with self.assertRaises(ValueError):
            validate_machine_data(data)

    def test_invalid_product_type(self):

        data = self.valid_data.copy()
        data["Type"] = "X"

        with self.assertRaises(ValueError):
            validate_machine_data(data)

    def test_invalid_numeric_value(self):

        data = self.valid_data.copy()
        data["Torque [Nm]"] = "invalid"

        with self.assertRaises(ValueError):
            validate_machine_data(data)

    def test_negative_value(self):

        data = self.valid_data.copy()
        data["Tool wear [min]"] = -10

        with self.assertRaises(ValueError):
            validate_machine_data(data)

    def test_nan_value(self):

        data = self.valid_data.copy()
        data["Torque [Nm]"] = float("nan")

        with self.assertRaises(ValueError):
            validate_machine_data(data)

    def test_infinite_value(self):

        data = self.valid_data.copy()
        data["Torque [Nm]"] = float("inf")

        with self.assertRaises(ValueError):
            validate_machine_data(data)

    def test_boolean_value(self):

        data = self.valid_data.copy()
        data["Torque [Nm]"] = True

        with self.assertRaises(ValueError):
            validate_machine_data(data)

    def test_invalid_input_format(self):

        with self.assertRaises(ValueError):
            validate_machine_data(["invalid"])

    def test_machine_prediction(self):

        result = get_machine_prediction(self.valid_data)

        self.assertTrue(result["success"])
        self.assertAlmostEqual(
            result["failure_probability"], 0.9898, places=4
        )
        self.assertEqual(result["failure_prediction"], 1)
        self.assertEqual(result["anomaly_detected"], 1)
        self.assertEqual(result["status"], "critical")
        self.assertEqual(result["source"], "simulated")


if __name__ == "__main__":
    unittest.main(verbosity=2)
    