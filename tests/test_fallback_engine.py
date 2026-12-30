import unittest

from src.assistant.fallback_engine import (
    generate_fallback_response
)


class TestFallbackEngine(unittest.TestCase):

    def setUp(self):

        self.context = {
            "available": True,
            "formatted_text": (
                "Machine ID: MACHINE-001\n"
                "Failure risk score: 99.95%\n"
                "Classification threshold: 70.0%\n"
                "Data source: simulated"
            )
        }

    def test_budget_fallback(self):

        result = generate_fallback_response(
            self.context,
            reason="budget_exceeded"
        )

        self.assertTrue(result["success"])
        self.assertTrue(result["fallback_used"])
        self.assertFalse(result["llm_used"])

        self.assertEqual(
            result["fallback_reason"],
            "budget_exceeded"
        )

    def test_llm_unavailable(self):

        result = generate_fallback_response(
            self.context,
            reason="llm_unavailable"
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["response_source"],
            "deterministic"
        )

    def test_preserve_complete_context(self):

        result = generate_fallback_response(
            self.context
        )

        self.assertIn(
            self.context["formatted_text"],
            result["response"]
        )

    def test_unavailable_context(self):

        result = generate_fallback_response({
            "available": False,
            "formatted_text": ""
        })

        self.assertFalse(result["success"])

        self.assertEqual(
            result["fallback_reason"],
            "context_unavailable"
        )

    def test_empty_context(self):

        result = generate_fallback_response({
            "available": True,
            "formatted_text": "   "
        })

        self.assertFalse(result["success"])

    def test_invalid_context(self):

        with self.assertRaises(ValueError):

            generate_fallback_response(None)

    def test_invalid_reason(self):

        with self.assertRaises(ValueError):

            generate_fallback_response(
                self.context,
                reason="unknown_reason"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
    