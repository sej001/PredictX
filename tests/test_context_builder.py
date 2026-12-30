import json
import unittest

from src.assistant.context_engine import (
    build_machine_context,
    select_context_types,
    extract_reading_id,
    build_question_context,
    optimize_machine_context,
    serialize_machine_context,
    prepare_ai_context
)


class TestContextBuilder(unittest.TestCase):

    MACHINE_ID = "MACHINE-001"

    # ==========================================
    # CONTEXT SELECTION TESTS
    # ==========================================

    def test_latest_context(self):
        self.assertEqual(
            select_context_types(
                "What is the current machine status?"
            ),
            ["latest"]
        )

    def test_health_context(self):
        self.assertEqual(
            select_context_types(
                "How many failures were detected?"
            ),
            ["health"]
        )

    def test_alert_context(self):
        self.assertEqual(
            select_context_types("Show recent alerts"),
            ["alerts"]
        )

    def test_historical_context(self):
        self.assertEqual(
            select_context_types(
                "Compare historical temperatures"
            ),
            ["historical"]
        )

    def test_local_shap_context(self):
        self.assertEqual(
            select_context_types(
                "Why was reading #46 flagged?"
            ),
            ["local_shap"]
        )

    def test_global_shap_context(self):
        self.assertEqual(
            select_context_types(
                "Which feature is most important?"
            ),
            ["global_shap"]
        )

    def test_multiple_contexts(self):
        self.assertEqual(
            select_context_types(
                "Show current status and recent alerts"
            ),
            ["latest", "alerts"]
        )

    def test_default_context(self):
        self.assertEqual(
            select_context_types("Hello"),
            ["latest"]
        )

    # ==========================================
    # READING ID TESTS
    # ==========================================

    def test_reading_id_extraction(self):
        self.assertEqual(
            extract_reading_id("Explain reading #46"),
            46
        )

    def test_missing_reading_id(self):
        self.assertIsNone(
            extract_reading_id("Current machine status")
        )

    # ==========================================
    # MULTILINGUAL ROUTING TESTS
    # ==========================================

    def test_hindi_context(self):
        self.assertIn(
            "latest",
            select_context_types(
                "वर्तमान मशीन की स्थिति"
            )
        )

    def test_japanese_context(self):
        self.assertIn(
            "latest",
            select_context_types(
                "現在の機械の状態"
            )
        )

    # ==========================================
    # ERROR HANDLING TESTS
    # ==========================================

    def test_empty_question(self):
        with self.assertRaises(ValueError):
            select_context_types("")

    def test_invalid_question(self):
        with self.assertRaises(ValueError):
            select_context_types(None)

    def test_invalid_context_type(self):
        with self.assertRaises(ValueError):
            build_machine_context(
                self.MACHINE_ID,
                ["invalid_context"]
            )

    def test_unknown_machine(self):
        context = build_machine_context(
            "MACHINE-999",
            ["latest"]
        )

        self.assertFalse(context["available"])

    def test_unknown_reading(self):
        context = build_machine_context(
            self.MACHINE_ID,
            ["local_shap"],
            reading_id=-1
        )

        self.assertFalse(context["available"])

    # ==========================================
    # BUILDER INTEGRATION TESTS
    # ==========================================

    def test_duplicate_contexts(self):
        context = build_machine_context(
            self.MACHINE_ID,
            ["latest", "latest", "health"]
        )

        self.assertEqual(
            context["context_types"],
            ["latest", "health"]
        )

    def test_selected_reading(self):
        context = build_question_context(
            "Why was reading #46 flagged?",
            self.MACHINE_ID
        )

        self.assertEqual(
            context["requested_reading_id"],
            46
        )

        self.assertEqual(
            context["contexts"]["local_shap"]["reading_id"],
            46
        )

    def test_context_optimization(self):
        context = build_question_context(
            "Why was reading #46 flagged?"
        )

        optimized = optimize_machine_context(context)

        self.assertLess(
            len(json.dumps(optimized)),
            len(json.dumps(context))
        )

        self.assertEqual(
            len(optimized["contexts"]["local_shap"]
                ["feature_contributions"]),
            8
        )

    def test_serialization_integrity(self):
        context = build_question_context(
            "Why was reading #46 flagged?"
        )

        serialized = serialize_machine_context(context)

        self.assertIsInstance(serialized, str)

        self.assertEqual(
            json.loads(serialized),
            optimize_machine_context(context)
        )

    def test_ai_context_preparation(self):
        result = prepare_ai_context(
            "Why was reading #46 flagged?"
        )

        self.assertTrue(result["available"])

        self.assertEqual(result["reading_id"], 46)

        self.assertEqual(
            result["context_characters"],
            len(result["context_text"])
        )

    def test_all_contexts(self):
        context = build_machine_context(
            self.MACHINE_ID,
            [
                "latest",
                "health",
                "alerts",
                "historical",
                "local_shap",
                "global_shap"
            ]
        )

        self.assertEqual(
            context["available_context_count"],
            6
        )

        serialized = serialize_machine_context(context)

        self.assertEqual(
            len(json.loads(serialized)["contexts"]),
            6
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
    