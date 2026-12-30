import unittest

from src.assistant.response_composer import (
    compose_assistant_response
)


class TestResponseComposer(unittest.TestCase):

    def setUp(self):

        self.context = {
            "available": True,
            "formatted_text": (
                "Reading #56: Failure score 0.09%\n"
                "Reading #46: Failure score 99.95%\n"
                "Classification threshold: 70%\n"
                "All readings are simulated."
            )
        }

        self.approved = [
            "Reading #56 was not flagged.",
            "Reading #46 was flagged."
        ]

    def test_valid_selection(self):

        result = compose_assistant_response(
            self.context,
            self.approved,
            {
                "success": True,
                "selected_statements": [
                    self.approved[0]
                ]
            }
        )

        self.assertTrue(result["success"])
        self.assertTrue(result["selection_used"])

    def test_preserve_missing_reading(self):

        result = compose_assistant_response(
            self.context,
            self.approved,
            {
                "success": True,
                "selected_statements": [
                    self.approved[0]
                ]
            }
        )

        self.assertIn(
            "Reading #46: Failure score 99.95%",
            result["response"]
        )

    def test_reject_unapproved_statement(self):

        result = compose_assistant_response(
            self.context,
            self.approved,
            {
                "success": True,
                "selected_statements": [
                    "The machine is completely safe."
                ]
            }
        )

        self.assertFalse(result["selection_used"])

        self.assertNotIn(
            "The machine is completely safe.",
            result["response"]
        )

    def test_preserve_limitations(self):

        result = compose_assistant_response(
            self.context,
            self.approved,
            {"success": False}
        )

        self.assertIn(
            "All readings are simulated.",
            result["response"]
        )

    def test_duplicate_highlights(self):

        result = compose_assistant_response(
            self.context,
            self.approved,
            {
                "success": True,
                "selected_statements": [
                    self.approved[0],
                    self.approved[0]
                ]
            }
        )

        self.assertEqual(
            len(result["highlights"]), 1
        )

    def test_failed_selection_fallback(self):

        result = compose_assistant_response(
            self.context,
            self.approved,
            {"success": False}
        )

        self.assertEqual(
            result["response"],
            self.context["formatted_text"]
        )

    def test_unavailable_context(self):

        result = compose_assistant_response(
            {"available": False},
            [],
            {"success": False}
        )

        self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main(verbosity=2)