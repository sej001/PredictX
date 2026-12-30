import json
from pathlib import Path


LOCALES_DIR = Path(__file__).resolve().parent / "locales"

SUPPORTED_LANGUAGES = {
    "English": "en",
    "हिन्दी": "hi",
    "日本語": "ja"
}


def load_translations(language="en"):

    if language not in SUPPORTED_LANGUAGES.values():
        language = "en"

    file_path = LOCALES_DIR / f"{language}.json"

    with open(file_path, "r", encoding="utf-8") as file:
        translations = json.load(file)

    return translations


def translate(key, language="en"):

    translations = load_translations(language)

    if key in translations:
        return translations[key]

    # Fallback to English
    english = load_translations("en")

    return english.get(key, key)


if __name__ == "__main__":

    for language in ["en", "hi", "ja"]:

        print(f"\nLanguage: {language}")

        print(translate("welcome", language))
        print(translate("machine_status", language))
        print(translate("ai_assistant", language))