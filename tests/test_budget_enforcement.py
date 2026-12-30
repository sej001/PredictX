import os
import unittest

from unittest.mock import patch

from src.assistant.llm_client import generate_ai_response


class TestBudgetEnforcement(unittest.TestCase):

    def test_oversized_prompt_blocks_gemini(self):

        with patch(
            "src.assistant.llm_client.genai.Client"
        ) as mock_client:

            result = generate_ai_response(
                user_message="A" * 5000
            )

            self.assertFalse(result["success"])

            self.assertEqual(
                result["error_code"],
                "PROMPT_BUDGET_EXCEEDED"
            )

            self.assertEqual(
                result["finish_reason"],
                "budget_exceeded"
            )

            mock_client.assert_not_called()

    def test_multilingual_oversized_prompt(self):

        with patch(
            "src.assistant.llm_client.genai.Client"
        ) as mock_client:

            result = generate_ai_response(
                user_message="機械の状態" * 1000
            )

            self.assertFalse(result["success"])

            self.assertEqual(
                result["error_code"],
                "PROMPT_BUDGET_EXCEEDED"
            )

            mock_client.assert_not_called()

    def test_valid_prompt_reaches_gemini(self):

        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-only-key"}
        ):

            with patch(
                "src.assistant.llm_client.genai.Client",
                side_effect=RuntimeError("Mock connection test")
            ) as mock_client:

                result = generate_ai_response(
                    user_message="What is the machine status?"
                )

                mock_client.assert_called_once()

                self.assertFalse(result["success"])

                self.assertEqual(
                    result["error_code"],
                    "GEMINI_CONNECTION_ERROR"
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)