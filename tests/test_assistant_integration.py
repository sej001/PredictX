import json
import unittest

from unittest.mock import patch

from src.assistant.assistant_engine import ask_assistant


class TestAssistantIntegration(unittest.TestCase):

    def setUp(self):

        self.prepared = {
            "available": True,
            "context_types": ["latest", "local_shap"]
        }

        self.formatted = {
            "available": True,
            "formatted_text": (
                "Reading #56: Failure score 0.09%\n"
                "Reading #46: Failure score 99.95%\n"
                "Classification threshold: 70%\n"
                "All readings are simulated."
            )
        }

        self.success_response = {
            "success": True,
            "response": "Machine analysis completed.",
            "response_time": 1.5,
            "prompt_tokens": 120,
            "generated_tokens": 30
        }

        module = "src.assistant.assistant_engine"

        patches = {
            "prepare_ai_context": self.prepared,
            "format_ai_context": self.formatted,
            "generate_ai_response": self.success_response
        }

        for name, value in patches.items():

            patcher = patch(
                f"{module}.{name}",
                return_value=value
            )

            mocked = patcher.start()

            setattr(self, name, mocked)

            self.addCleanup(patcher.stop)

    def test_generative_response(self):

        result = ask_assistant(
            "Explain the machine readings."
        )

        self.assertTrue(result["success"])
        self.assertTrue(result["llm_used"])
        self.assertFalse(result["fallback_used"])
        self.assertEqual(result["response_source"], "generative")
        self.assertFalse(result["response_verified"])

        self.assertEqual(
            result["response"],
            self.success_response["response"]
        )

    def test_preserve_both_readings_in_context(self):

        ask_assistant("Explain both readings.")

        prompt = json.loads(
            self.generate_ai_response.call_args.kwargs["user_message"]
        )

        self.assertIn(
            "Reading #56: Failure score 0.09%",
            prompt["machine_context"]
        )

        self.assertIn(
            "Reading #46: Failure score 99.95%",
            prompt["machine_context"]
        )

    def test_preserve_limitations_in_context(self):

        ask_assistant("Explain the machine readings.")

        prompt = json.loads(
            self.generate_ai_response.call_args.kwargs["user_message"]
        )

        self.assertIn(
            "All readings are simulated.",
            prompt["machine_context"]
        )

    def test_budget_fallback(self):

        self.generate_ai_response.return_value = {
            "success": False,
            "error_code": "PROMPT_BUDGET_EXCEEDED"
        }

        result = ask_assistant("Give me all machine information.")

        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["fallback_reason"], "budget_exceeded")
        self.assertEqual(self.generate_ai_response.call_count, 2)

        self.assertIn(
            self.formatted["formatted_text"],
            result["response"]
        )

    def test_budget_retry_success(self):

        self.generate_ai_response.side_effect = [
            {
                "success": False,
                "error_code": "PROMPT_BUDGET_EXCEEDED"
            },
            self.success_response
        ]

        result = ask_assistant(
            "Explain the machine status.",
            conversation_history=[
                {"role": "user", "content": "Hello"}
            ]
        )

        self.assertTrue(result["success"])
        self.assertFalse(result["fallback_used"])
        self.assertEqual(self.generate_ai_response.call_count, 2)

        second_prompt = json.loads(
            self.generate_ai_response.call_args.kwargs["user_message"]
        )

        self.assertNotIn(
            "conversation_history",
            second_prompt
        )

    def test_generation_failure(self):

        self.generate_ai_response.return_value = {
            "success": False,
            "error_code": "GEMINI_CONNECTION_ERROR"
        }

        result = ask_assistant("What is the machine status?")

        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["response_source"], "deterministic")
        self.assertEqual(result["fallback_reason"], "generation_failed")

        self.assertIn(
            self.formatted["formatted_text"],
            result["response"]
        )

    def test_empty_question(self):

        result = ask_assistant("")

        self.assertFalse(result["success"])

        self.generate_ai_response.assert_not_called()
        self.prepare_ai_context.assert_not_called()

    def test_unavailable_context(self):

        self.format_ai_context.return_value = {
            "available": False,
            "formatted_text": ""
        }

        result = ask_assistant(
            "What is the machine status?",
            machine_id="MACHINE-999"
        )

        prompt = json.loads(
            self.generate_ai_response.call_args.kwargs["user_message"]
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            prompt["machine_context"],
            "Machine information is unavailable."
        )

    def test_conversation_history(self):

        ask_assistant(
            "Explain this.",
            conversation_history=[
                {"role": "system", "content": "Invalid role"},
                {"role": "user", "content": "A" * 500},
                {"role": "assistant", "content": "Previous response"}
            ]
        )

        prompt = json.loads(
            self.generate_ai_response.call_args.kwargs["user_message"]
        )

        history = prompt["conversation_history"]

        self.assertEqual(len(history), 2)
        self.assertEqual(len(history[0]["content"]), 300)
        self.assertEqual(history[1]["role"], "assistant")

    def test_llm_metrics(self):

        result = ask_assistant("Explain the machine data.")

        self.assertEqual(
            result["llm_metrics"]["prompt_tokens"], 120
        )

        self.assertEqual(
            result["llm_metrics"]["generated_tokens"], 30
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)