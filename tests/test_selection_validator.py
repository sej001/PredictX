import unittest

from src.assistant.selection_engine import (
    validate_selected_ids
)


class TestSelectionValidator(unittest.TestCase):

    def test_valid_selection(self):

        result = validate_selected_ids(
            "[1, 2, 3]", 7
        )

        self.assertEqual(result, [1, 2, 3])

    def test_out_of_range_id(self):

        self.assertIsNone(
            validate_selected_ids("[1, 99]", 7)
        )

    def test_negative_id(self):

        self.assertIsNone(
            validate_selected_ids("[-1, 2]", 7)
        )

    def test_zero_id(self):

        self.assertIsNone(
            validate_selected_ids("[0, 2]", 7)
        )

    def test_duplicate_ids(self):

        self.assertIsNone(
            validate_selected_ids("[1, 1, 2]", 7)
        )

    def test_invalid_json(self):

        self.assertIsNone(
            validate_selected_ids(
                "I selected statements 1 and 2.", 7
            )
        )

    def test_empty_selection(self):

        self.assertIsNone(
            validate_selected_ids("[]", 7)
        )

    def test_string_ids(self):

        self.assertIsNone(
            validate_selected_ids('["1", "2"]', 7)
        )

    def test_boolean_ids(self):

        self.assertIsNone(
            validate_selected_ids("[true, 2]", 7)
        )

    def test_selection_limit(self):

        self.assertIsNone(
            validate_selected_ids(
                "[1, 2, 3, 4, 5, 6, 7, 8, 9]",
                10
            )
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)