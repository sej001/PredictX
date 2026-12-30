import time
from pprint import pprint

from src.monitoring.monitor import monitor_machine

from database.db_manager import (
    upgrade_database,
    save_machine_reading
)
from src.monitoring.simulator import (
    SimulationModeUnavailable
)

VALID_MODES = [
    "normal",
    "high_temperature",
    "high_torque",
    "high_tool_wear",
    "failure",
    "random"
]


def start_monitoring(interval=60, mode="random"):

    if interval <= 0:
        raise ValueError("Interval must be greater than zero")

    if mode not in VALID_MODES:
        raise ValueError(f"Invalid simulation mode: {mode}")

    # Ensure database schema is up to date
    upgrade_database()

    print("=" * 50)
    print("PredictX Live Monitoring Started")
    print(f"Machine: MACHINE-001")
    print(f"Simulation mode: {mode}")
    print(f"Update interval: {interval} seconds")
    print("Press Ctrl+C to stop monitoring")
    print("=" * 50)

    try:

        while True:

            # Generate scenario-based predictions
            result = monitor_machine(mode=mode)

            # Save results
            save_machine_reading(result)

            # Display results
            print("\n" + "=" * 50)
            pprint(result)

            if result["failure_prediction"] == 1:
                print("ALERT: Machine failure predicted!")

            if result["anomaly_detected"] == 1:
                print("WARNING: Anomaly detected!")

            if (
                result["failure_prediction"] == 0
                and result["anomaly_detected"] == 0
            ):
                print("STATUS: No alerts")

            print("=" * 50)

            time.sleep(interval)

    except KeyboardInterrupt:

        print("\nPredictX Monitoring Stopped")

    except SimulationModeUnavailable as error:

        print(
            f"\nPredictX monitoring stopped: {error}"
        )


if __name__ == "__main__":

    start_monitoring(
        interval=60,
        mode="random"
    )