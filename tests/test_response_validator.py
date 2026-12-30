import unittest

from src.assistant.response_validator import (
    validate_ai_explanation
)


class TestResponseValidator(unittest.TestCase):

    def setUp(self):

        self.approved = [
            "The latest simulated reading was not flagged.",
            "The model failure score is 0.09%.",
            "No anomaly was detected."
        ]

    def test_approved_explanation(self):

        result = validate_ai_explanation(
            "The model failure score is 0.09%.",
            self.approved
        )

        self.assertTrue(result["valid"])

    def test_invented_number(self):

        result = validate_ai_explanation(
            "The model failure score is 85%.",
            self.approved
        )

        self.assertFalse(result["valid"])

    def test_unsupported_machine_status(self):

        result = validate_ai_explanation(
            "The machine is stable.",
            self.approved
        )

        self.assertFalse(result["valid"])

    def test_unsupported_causation(self):

        result = validate_ai_explanation(
            "High torque caused the machine failure.",
            self.approved
        )

        self.assertFalse(result["valid"])

    def test_empty_response(self):

        result = validate_ai_explanation(
            "",
            self.approved
        )

        self.assertFalse(result["valid"])

    def test_whitespace_normalization(self):

        result = validate_ai_explanation(
            "  No anomaly was detected.  ",
            self.approved
        )

        self.assertTrue(result["valid"])

    def test_invalid_approved_statements(self):

        with self.assertRaises(ValueError):

            validate_ai_explanation(
                "Machine status",
                None
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)