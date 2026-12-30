import logging

from datetime import datetime, timezone
from threading import Event, Lock, Thread

from config.settings_manager import (
    VALID_INTERVALS,
    VALID_MODES
)


logger = logging.getLogger(__name__)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class ModeUnavailable(Exception):
    pass


# ==========================================
# MONITORING DEPENDENCIES
# ==========================================

def prepare_monitoring(mode):

    from database.db_manager import upgrade_database

    from src.monitoring.simulator import (
        get_dataset_registry
    )

    active = get_dataset_registry().get_active_dataset()

    if mode not in active["supported_modes"]:

        raise ModeUnavailable(
            "The active dataset does not support this mode."
        )

    upgrade_database()


def generate_prediction(mode):

    from src.monitoring.monitor import monitor_machine

    from src.monitoring.simulator import (
        SimulationModeUnavailable
    )

    try:

        return monitor_machine(mode=mode)

    except SimulationModeUnavailable as error:

        raise ModeUnavailable(
            "The active dataset no longer supports "
            "this simulation mode."
        ) from error


def persist_reading(result):

    from database.db_manager import save_machine_reading

    save_machine_reading(result)


# ==========================================
# MONITORING CONTROLLER
# ==========================================

class MonitoringController:

    def __init__(
        self,
        prepare=prepare_monitoring,
        predict=generate_prediction,
        save=persist_reading
    ):

        self._prepare = prepare
        self._predict = predict
        self._save = save

        self._lock = Lock()

        self._thread = None
        self._stop_event = None

        self._state = {
            "status": "stopped",
            "machine_id": "MACHINE-001",
            "source": "simulated",
            "mode": None,
            "interval": None,
            "started_at": None,
            "stopped_at": None,
            "last_reading_at": None,
            "readings_saved": 0,
            "last_error": None,
        }

    # ==========================================
    # GET MONITORING STATUS
    # ==========================================

    def get_status(self):

        with self._lock:

            return self._state.copy()

    # ==========================================
    # START MONITORING
    # ==========================================

    def start(self, interval=60, mode="random"):

        if (
            type(interval) is not int
            or interval not in VALID_INTERVALS
        ):

            raise ValueError(
                "Invalid monitoring interval."
            )

        if (
            not isinstance(mode, str)
            or mode not in VALID_MODES
        ):

            raise ValueError(
                "Invalid simulation mode."
            )

        with self._lock:

            # Prevent duplicate monitoring threads.

            if self._thread is not None:

                return False

            self._stop_event = Event()

            self._state.update(
                status="starting",
                mode=mode,
                interval=interval,
                started_at=utc_now(),
                stopped_at=None,
                last_reading_at=None,
                readings_saved=0,
                last_error=None,
            )

            self._thread = Thread(
                target=self._run,
                args=(
                    interval,
                    mode,
                    self._stop_event
                ),
                name="PredictX-Monitoring",
                daemon=True,
            )

            try:

                self._thread.start()

            except Exception:

                self._thread = None
                self._stop_event = None

                self._state.update(
                    status="error",
                    stopped_at=utc_now(),
                    last_error=(
                        "Could not start the monitoring thread."
                    ),
                )

                raise

            return True

    # ==========================================
    # STOP MONITORING
    # ==========================================

    def stop(self):

        with self._lock:

            if (
                self._thread is None
                or self._state["status"] == "stopping"
            ):

                return False

            self._state["status"] = "stopping"

            self._stop_event.set()

            return True

    # ==========================================
    # BACKGROUND MONITORING LOOP
    # ==========================================

    def _run(self, interval, mode, stop_event):

        error_message = None

        try:

            self._prepare(mode)

            with self._lock:

                if stop_event.is_set():

                    return

                self._state["status"] = "running"

            while not stop_event.is_set():

                # Generate simulated data and ML predictions.

                result = self._predict(mode)

                if stop_event.is_set():

                    break

                # Save readings to the monitoring database.

                self._save(result)

                with self._lock:

                    self._state["readings_saved"] += 1

                    self._state["last_reading_at"] = (
                        result["timestamp"]
                    )

                # Interruptible waiting interval.

                if stop_event.wait(interval):

                    break

        except ModeUnavailable as error:

            error_message = str(error)

            logger.warning(
                "Monitoring stopped: %s",
                error
            )

        except Exception:

            error_message = (
                "Monitoring failed. Check the server logs."
            )

            logger.exception(
                "PredictX monitoring failed"
            )

        finally:

            with self._lock:

                self._state.update(
                    status=(
                        "error" if error_message else "stopped"
                    ),
                    stopped_at=utc_now(),
                    last_error=error_message,
                )

                self._thread = None
                self._stop_event = None


# ==========================================
# SHARED MONITORING INSTANCE
# ==========================================

monitoring_controller = MonitoringController()