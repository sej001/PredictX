import sqlite3

from threading import Lock

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request
)

from flask_wtf.csrf import CSRFError

from config.settings_manager import (
    load_settings,
    save_settings,
    VALID_INTERVALS,
    VALID_MODES
)

from src.monitoring.monitoring_controller import (
    monitoring_controller
)

from src.datasets.dataset_registry import (
    DatasetRegistryError
)

from web.routes.datasets import get_registry

from web.services.authorization_service import (
    permission_required
)


# ==========================================
# MONITORING BLUEPRINT
# ==========================================

monitoring_bp = Blueprint(
    "monitoring",
    __name__,
    url_prefix="/api/monitoring"
)

operation_lock = Lock()


# ==========================================
# RESPONSE HELPERS
# ==========================================

def get_controller():

    return current_app.config.get(
        "MONITORING_CONTROLLER",
        monitoring_controller
    )


def success(data, message=None, status=200):

    return jsonify(
        success=True,
        data=data,
        message=message
    ), status


def failure(code, message, status=400):

    return jsonify(
        success=False,
        error=code,
        message=message
    ), status


def configuration_data(settings, active):

    return {
        "simulation_mode": settings["simulation_mode"],

        "monitoring_interval": settings["monitoring_interval"],

        "allowed_intervals": list(VALID_INTERVALS),

        "supported_modes": active["supported_modes"],

        "dataset_id": active["id"],

        "dataset_filename": active["filename"],
    }


# ==========================================
# CACHE AND ERROR HANDLING
# ==========================================

@monitoring_bp.after_request
def prevent_caching(response):

    response.headers["Cache-Control"] = (
        "no-store, private"
    )

    return response


@monitoring_bp.errorhandler(CSRFError)
def invalid_csrf(error):

    return failure(
        "INVALID_CSRF",
        "Refresh the page and try again.",
        400
    )


@monitoring_bp.errorhandler(OSError)
@monitoring_bp.errorhandler(sqlite3.Error)
@monitoring_bp.errorhandler(DatasetRegistryError)
@monitoring_bp.errorhandler(RuntimeError)
def monitoring_error(error):

    current_app.logger.exception(
        "Monitoring API operation failed."
    )

    return failure(
        "MONITORING_ERROR",
        "The monitoring operation could not be completed.",
        500,
    )


# ==========================================
# GET MONITORING STATUS
# ==========================================

@monitoring_bp.get("/status")
@permission_required("monitoring.view")
def status():

    return success(
        get_controller().get_status()
    )


# ==========================================
# GET MONITORING CONFIGURATION
# ==========================================

@monitoring_bp.get("/configuration")
@permission_required("monitoring.view")
def configuration():

    with operation_lock:

        settings = load_settings()

        active = get_registry().get_active_dataset()

        return success(
            configuration_data(settings, active)
        )


# ==========================================
# START MONITORING
# ==========================================

@monitoring_bp.post("/start")
@permission_required("monitoring.start")
def start():

    if request.args or request.get_data():

        return failure(
            "UNEXPECTED_INPUT",
            "Start uses the saved administrator configuration."
        )

    with operation_lock:

        controller = get_controller()

        if controller.get_status()["status"] not in (
            "stopped", "error"
        ):

            return failure(
                "MONITORING_BUSY",
                "Monitoring is already active.",
                409
            )

        settings = load_settings()

        active = get_registry().get_active_dataset()

        if (
            settings["simulation_mode"]
            not in active["supported_modes"]
        ):

            return failure(
                "MODE_UNAVAILABLE",
                "The saved simulation mode is unsupported "
                "by the active dataset."
            )

        started = controller.start(
            interval=settings["monitoring_interval"],
            mode=settings["simulation_mode"],
        )

        if not started:

            return failure(
                "MONITORING_BUSY",
                "Monitoring is already active.",
                409
            )

        return success(
            controller.get_status(),
            "Monitoring start requested.",
            202
        )


# ==========================================
# STOP MONITORING
# ==========================================

@monitoring_bp.post("/stop")
@permission_required("monitoring.stop")
def stop():

    if request.args or request.get_data():

        return failure(
            "UNEXPECTED_INPUT",
            "Stop does not accept parameters."
        )

    with operation_lock:

        controller = get_controller()

        if not controller.stop():

            return failure(
                "MONITORING_NOT_ACTIVE",
                "Monitoring is stopped or already stopping.",
                409,
            )

        return success(
            controller.get_status(),
            "Monitoring stop requested.",
            202
        )


# ==========================================
# UPDATE CONFIGURATION — ADMIN ONLY
# ==========================================

@monitoring_bp.put("/configuration")
@permission_required("monitoring.configure")
def update_configuration():

    if not request.is_json:

        return failure(
            "INVALID_CONTENT_TYPE",
            "Provide JSON configuration.",
            415
        )

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or set(data) != {
        "simulation_mode",
        "monitoring_interval"
    }:

        return failure(
            "INVALID_CONFIGURATION",
            "Provide simulation_mode and monitoring_interval only."
        )

    mode = data["simulation_mode"]

    interval = data["monitoring_interval"]

    if not isinstance(mode, str) or mode not in VALID_MODES:

        return failure(
            "INVALID_MODE",
            "Invalid simulation mode."
        )

    if type(interval) is not int or interval not in VALID_INTERVALS:

        return failure(
            "INVALID_INTERVAL",
            "Invalid monitoring interval."
        )

    with operation_lock:

        controller = get_controller()

        if controller.get_status()["status"] not in (
            "stopped", "error"
        ):

            return failure(
                "MONITORING_BUSY",
                "Stop monitoring before changing configuration.",
                409,
            )

        active = get_registry().get_active_dataset()

        if mode not in active["supported_modes"]:

            return failure(
                "MODE_UNAVAILABLE",
                "The active dataset does not support this simulation mode."
            )

        settings = load_settings()

        settings.update(
            simulation_mode=mode,
            monitoring_interval=interval
        )

        saved = save_settings(settings)

        return success(
            configuration_data(saved, active),
            "Monitoring configuration saved."
        )