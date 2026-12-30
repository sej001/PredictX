import os
import unittest

from types import SimpleNamespace
from unittest.mock import patch

from src.assistant.llm_client import (
    generate_ai_response,
    MODEL_NAME
)


class TestLLMIntegration(unittest.TestCase):

    def setUp(self):

        env_patcher = patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-only-key"}
        )

        env_patcher.start()
        self.addCleanup(env_patcher.stop)

        client_patcher = patch(
            "src.assistant.llm_client.genai.Client"
        )

        self.mock_client = client_patcher.start()

        self.addCleanup(client_patcher.stop)

        self.mock_generate = (
            self.mock_client.return_value
            .__enter__.return_value
            .models.generate_content
        )

        self.mock_response = SimpleNamespace(
            text="Predictive maintenance helps identify potential failures.",
            candidates=[
                SimpleNamespace(finish_reason="STOP")
            ],
            usage_metadata=SimpleNamespace(
                prompt_token_count=100,
                candidates_token_count=20,
                total_token_count=120
            )
        )

        self.mock_generate.return_value = self.mock_response

    def test_successful_generation(self):

        result = generate_ai_response(
            "What is predictive maintenance?"
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["provider"], "google_gemini")
        self.assertEqual(result["model"], MODEL_NAME)
        self.assertEqual(result["response"], self.mock_response.text)
        self.assertEqual(result["finish_reason"], "stop")

        self.mock_generate.assert_called_once()

    def test_empty_message(self):

        result = generate_ai_response("")

        self.assertFalse(result["success"])
        self.assertIsNone(result["response"])

        self.mock_client.assert_not_called()

    def test_missing_api_key(self):

        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):

            result = generate_ai_response(
                "Explain predictive maintenance."
            )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["error_code"],
            "API_KEY_MISSING"
        )

        self.mock_client.assert_not_called()

    def test_empty_response(self):

        self.mock_response.text = ""

        result = generate_ai_response(
            "Explain the machine status."
        )

        self.assertFalse(result["success"])
        self.assertIsNone(result["response"])

    def test_incomplete_response(self):

        self.mock_response.candidates = [
            SimpleNamespace(finish_reason="MAX_TOKENS")
        ]

        result = generate_ai_response(
            "Explain the machine status."
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["finish_reason"],
            "MAX_TOKENS"
        )

    def test_connection_failure(self):

        self.mock_generate.side_effect = RuntimeError(
            "Simulated connection failure"
        )

        result = generate_ai_response(
            "Explain the machine status."
        )

        self.assertFalse(result["success"])

        self.assertEqual(
            result["error_code"],
            "GEMINI_CONNECTION_ERROR"
        )

    def test_token_metrics(self):

        result = generate_ai_response("Hello.")

        self.assertEqual(result["prompt_tokens"], 100)
        self.assertEqual(result["generated_tokens"], 20)
        self.assertEqual(result["total_tokens"], 120)

    def test_system_prompt(self):

        generate_ai_response(
            user_message="Explain the machine status.",
            system_prompt="Answer concisely."
        )

        arguments = self.mock_generate.call_args.kwargs

        self.assertEqual(arguments["model"], MODEL_NAME)

        self.assertIn(
            "Answer concisely.",
            arguments["config"].system_instruction
        )

        self.assertIn(
            "Never invent machine readings",
            arguments["config"].system_instruction
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)