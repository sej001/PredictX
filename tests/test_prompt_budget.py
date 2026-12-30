import unittest

from src.assistant.token_manager import (
    validate_prompt_budget
)


class TestPromptBudget(unittest.TestCase):

    def test_small_prompt(self):

        result = validate_prompt_budget(
            system_prompt="Answer accurately.",
            user_message="Machine score: 0.09%"
        )

        self.assertTrue(result["allowed"])

    def test_oversized_prompt(self):

        result = validate_prompt_budget(
            system_prompt="Answer accurately.",
            user_message="A" * 5000
        )

        self.assertFalse(result["allowed"])

        self.assertTrue(
            result["requires_reduction"]
        )

    def test_exact_budget(self):

        result = validate_prompt_budget(
            system_prompt="",
            user_message="A" * 3328
        )

        self.assertTrue(result["allowed"])

    def test_budget_exceeded_by_one(self):

        result = validate_prompt_budget(
            system_prompt="",
            user_message="A" * 3329
        )

        self.assertFalse(result["allowed"])

    def test_hindi_prompt(self):

        result = validate_prompt_budget(
            system_prompt="Answer accurately.",
            user_message="मशीन की स्थिति क्या है?"
        )

        self.assertTrue(result["allowed"])

    def test_japanese_prompt(self):

        result = validate_prompt_budget(
            system_prompt="Answer accurately.",
            user_message="機械の状態を教えてください。"
        )

        self.assertTrue(result["allowed"])

    def test_invalid_input(self):

        with self.assertRaises(ValueError):

            validate_prompt_budget(
                system_prompt=None,
                user_message="Machine status"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)