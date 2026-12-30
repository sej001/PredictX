import json
from pathlib import Path


# ==========================================
# CONFIGURATION PATH
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

SETTINGS_PATH = BASE_DIR / "config" / "settings.json"


# ==========================================
# DEFAULT SETTINGS
# ==========================================

DEFAULT_SETTINGS = {
    "language": "en",
    "machine_id": "MACHINE-001",
    "monitoring_interval": 60,
    "simulation_mode": "random",
    "auto_refresh": True
}


# ==========================================
# VALID CONFIGURATION VALUES
# ==========================================

VALID_LANGUAGES = ["en", "hi", "ja"]

VALID_INTERVALS = [10, 30, 60, 120]

VALID_MODES = [
    "random",
    "normal",
    "high_temperature",
    "high_torque",
    "high_tool_wear",
    "failure"
]


# ==========================================
# VALIDATE SETTINGS
# ==========================================

def validate_settings(settings):

    if not isinstance(settings, dict):
        raise ValueError("Settings must be a dictionary.")

    validated = DEFAULT_SETTINGS.copy()

    if settings.get("language") in VALID_LANGUAGES:
        validated["language"] = settings["language"]

    if settings.get("machine_id") == "MACHINE-001":
        validated["machine_id"] = settings["machine_id"]

    if (
        type(settings.get("monitoring_interval")) is int
        and settings["monitoring_interval"] in VALID_INTERVALS
    ):
        validated["monitoring_interval"] = (
            settings["monitoring_interval"]
        )

    if settings.get("simulation_mode") in VALID_MODES:
        validated["simulation_mode"] = (
            settings["simulation_mode"]
        )

    if isinstance(settings.get("auto_refresh"), bool):
        validated["auto_refresh"] = settings["auto_refresh"]

    return validated


# ==========================================
# LOAD SETTINGS
# ==========================================

def load_settings():

    if not SETTINGS_PATH.exists():
        return DEFAULT_SETTINGS.copy()

    try:

        with open(
            SETTINGS_PATH,
            "r",
            encoding="utf-8"
        ) as file:

            settings = json.load(file)

        return validate_settings(settings)

    except (OSError, ValueError):

        return DEFAULT_SETTINGS.copy()


# ==========================================
# SAVE SETTINGS
# ==========================================

def save_settings(settings):

    validated = validate_settings(settings)

    SETTINGS_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        SETTINGS_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            validated,
            file,
            indent=4,
            ensure_ascii=False
        )

    return validated


# ==========================================
# RESET SETTINGS
# ==========================================

def reset_settings():

    return save_settings(DEFAULT_SETTINGS.copy())