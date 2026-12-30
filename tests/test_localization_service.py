import unittest

from web.services.localization_service import (
    LANGUAGES, normalize_language, translate,
)


class TestLocalizationService(unittest.TestCase):
    def test_supported_languages(self):
        self.assertEqual(set(LANGUAGES), {"en", "hi", "ja"})

    def test_default_english(self):
        for language in (None, "xx", "", 42):
            self.assertEqual(normalize_language(language), "en")
            self.assertEqual(translate("Overview", language), "Overview")

    def test_hindi(self):
        self.assertEqual(translate("Overview", "hi"), "अवलोकन")

    def test_japanese(self):
        self.assertEqual(translate("Personal Settings", "ja"), "個人設定")

    def test_untranslated_text_is_preserved(self):
        self.assertEqual(translate("MACHINE-001", "ja"), "MACHINE-001")

    def test_every_navigation_label_translated(self):
        labels = (
            "Overview", "Live Monitoring", "Control Center", "Alert Center",
            "Historical Analytics", "AI Explainability", "User Management",
            "Dataset Management", "Activity Logs", "System Settings",
            "Personal Settings", "Workspace", "Administration", "Account",
        )
        for label in labels:
            for language in ("hi", "ja"):
                with self.subTest(label=label, language=language):
                    self.assertNotEqual(translate(label, language), label)


if __name__ == "__main__":
    unittest.main()
