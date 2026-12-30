import json
from src.analytics.historical_analysis import (
    get_historical_summary
)
from database.db_manager import (
    get_filtered_history
)


# ==========================================
# MACHINE HEALTH SUMMARY CONTEXT
# ==========================================

def get_machine_health_context(
    machine_id=None
):

    history = get_filtered_history(
        machine_id=machine_id
    )

    # Handle unavailable machine history

    if history.empty:

        return {
            "available": False,
            "machine_id": machine_id,
            "message": "No machine history found."
        }

    # Reuse existing historical analytics

    summary = get_historical_summary(
        history
    )

    # Calculate reading distribution

    total_readings = int(
        summary["total_readings"]
    )

    normal_readings = int(
        summary["normal_readings"]
    )

    flagged_readings = int(
        summary["flagged_readings"]
    )

    normal_percentage = round(
        normal_readings / total_readings * 100,
        2
    )

    flagged_percentage = round(
        flagged_readings / total_readings * 100,
        2
    )

    # Build structured health context

    context = {

        "available": True,

        "machine_id": (
            machine_id
            if machine_id is not None
            else "all"
        ),

        "data_source": "simulated",

        "monitoring_period": {

            "first_reading_utc": (
                history["timestamp"]
                .min()
                .isoformat()
            ),

            "latest_reading_utc": (
                history["timestamp"]
                .max()
                .isoformat()
            )

        },

        "reading_summary": {

            "total_readings": total_readings,

            "normal_readings": normal_readings,

            "flagged_readings": flagged_readings,

            "failure_readings": int(
                summary["failure_readings"]
            ),

            "anomaly_readings": int(
                summary["anomaly_readings"]
            ),

            "normal_reading_percentage": (
                normal_percentage
            ),

            "flagged_reading_percentage": (
                flagged_percentage
            )

        },

        "failure_score_summary": {

            "average_failure_score_percent": float(
                summary["average_failure_score"]
            ),

            "maximum_failure_score_percent": float(
                summary["maximum_failure_score"]
            )

        },

        "data_notice": (
            "Statistics describe stored simulated "
            "observations and model predictions. "
            "Failure and anomaly counts may overlap. "
            "These statistics do not establish actual "
            "machine reliability or physical health."
        )

    }

    return context


# ==========================================
# LATEST MACHINE READING CONTEXT
# ==========================================

def get_latest_machine_context(
    machine_id=None
):

    history = get_filtered_history(
        machine_id=machine_id
    )

    # Handle unavailable machine readings

    if history.empty:

        return {

            "available": False,

            "machine_id": machine_id,

            "message": "No machine readings found."

        }

    # Select latest reading

    history = history.sort_values(
        ["timestamp", "id"],
        ascending=True
    )

    latest = history.iloc[-1]

    # Extract prediction flags

    failure_detected = bool(
        latest["failure_prediction"] == 1
    )

    anomaly_detected = bool(
        latest["anomaly_detected"] == 1
    )

    # Determine machine status

    if failure_detected and anomaly_detected:

        status = "failure_and_anomaly_flagged"

    elif failure_detected:

        status = "failure_flagged"

    elif anomaly_detected:

        status = "anomaly_flagged"

    else:

        status = "normal_prediction"

    # Build structured machine context

    context = {

        "available": True,

        "machine_id": str(
            latest["machine_id"]
        ),

        "reading_id": int(
            latest["id"]
        ),

        "timestamp_utc": (
            latest["timestamp"].isoformat()
        ),

        "data_source": str(
            latest["source"]
        ),

        "simulation_mode": str(
            latest.get(
                "simulation_mode",
                "unknown"
            )
        ),

        "machine_status": status,

        "sensor_readings": {

            "product_type": str(
                latest["product_type"]
            ),

            "air_temperature_K": float(
                latest["air_temperature"]
            ),

            "process_temperature_K": float(
                latest["process_temperature"]
            ),

            "rotational_speed_rpm": int(
                latest["rotational_speed"]
            ),

            "torque_Nm": float(
                latest["torque"]
            ),

            "tool_wear_min": int(
                latest["tool_wear"]
            )

        },

        "prediction": {

            "failure_score_percent": round(
                float(
                    latest["failure_probability"]
                ) * 100,
                2
            ),

            "failure_detected": failure_detected,

            "anomaly_detected": anomaly_detected,

            "prediction_source": (
                "Stored model prediction"
            )

        },

        "data_notice": (
            "PredictX uses simulated machine data. "
            "Model flags do not confirm actual "
            "mechanical faults. Failure scores "
            "are not calibrated probabilities."
        )

    }

    return context


# ==========================================
# CONTEXT ENGINE TEST
# ==========================================

if __name__ == "__main__":
    print("\nMachine Health Summary:\n")

    health_context = get_machine_health_context(
        machine_id="MACHINE-001"
    )

    print(
        json.dumps(
            health_context,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nUnknown Machine Health Test:\n")

    print(
        json.dumps(
            get_machine_health_context(
                machine_id="MACHINE-999"
            ),
            indent=4
        )
    )
    print("=" * 60)
    print("PredictX Machine Context Engine")
    print("=" * 60)

    print("\nLatest Machine Context:\n")

    context = get_latest_machine_context(
        machine_id="MACHINE-001"
    )

    print(
        json.dumps(
            context,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nUnknown Machine Test:\n")

    unknown_context = get_latest_machine_context(
        machine_id="MACHINE-999"
    )

    print(
        json.dumps(
            unknown_context,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\n" + "=" * 60)

