
import pandas as pd

from database.db_manager import get_filtered_history


# ==========================================
# SENSOR CONFIGURATION
# ==========================================

SENSOR_COLUMNS = [
    "air_temperature",
    "process_temperature",
    "rotational_speed",
    "torque",
    "tool_wear"
]


# ==========================================
# LOAD HISTORICAL DATA
# ==========================================

def load_historical_data(
    machine_id=None,
    start_time=None,
    end_time=None,
    failures_only=False,
    anomalies_only=False
):

    history = get_filtered_history(
        machine_id=machine_id,
        start_time=start_time,
        end_time=end_time,
        failures_only=failures_only,
        anomalies_only=anomalies_only
    )

    return history


# ==========================================
# HISTORICAL SUMMARY
# ==========================================

def get_historical_summary(history):

    if history.empty:
        return {
            "total_readings": 0,
            "normal_readings": 0,
            "flagged_readings": 0,
            "failure_readings": 0,
            "anomaly_readings": 0,
            "average_failure_score": 0.0,
            "maximum_failure_score": 0.0
        }

    failure_mask = history["failure_prediction"] == 1
    anomaly_mask = history["anomaly_detected"] == 1

    flagged_mask = failure_mask | anomaly_mask

    return {
        "total_readings": len(history),

        "normal_readings": int(
            (~flagged_mask).sum()
        ),

        "flagged_readings": int(
            flagged_mask.sum()
        ),

        "failure_readings": int(
            failure_mask.sum()
        ),

        "anomaly_readings": int(
            anomaly_mask.sum()
        ),

        "average_failure_score": round(
            float(history["failure_probability"].mean()) * 100,
            2
        ),

        "maximum_failure_score": round(
            float(history["failure_probability"].max()) * 100,
            2
        )
    }


# ==========================================
# SENSOR STATISTICS
# ==========================================

def get_sensor_statistics(history):

    if history.empty:
        return pd.DataFrame(
            columns=[
                "minimum",
                "average",
                "maximum",
                "standard_deviation"
            ]
        )

    statistics = history[SENSOR_COLUMNS].agg(
        ["min", "mean", "max", "std"]
    ).T

    statistics.columns = [
        "minimum",
        "average",
        "maximum",
        "standard_deviation"
    ]

    return statistics.round(2)


# ==========================================
# DAILY ALERT ANALYSIS
# ==========================================

def get_daily_alerts(history):

    if history.empty:
        return pd.DataFrame(
            columns=[
                "date",
                "total_readings",
                "failure_alerts",
                "anomaly_alerts",
                "total_alerts"
            ]
        )

    data = history.copy()

    data["date"] = data["timestamp"].dt.date

    data["alert"] = (
        (data["failure_prediction"] == 1)
        | (data["anomaly_detected"] == 1)
    ).astype(int)

    daily_alerts = data.groupby("date").agg(
        total_readings=("id", "count"),
        failure_alerts=("failure_prediction", "sum"),
        anomaly_alerts=("anomaly_detected", "sum"),
        total_alerts=("alert", "sum")
    ).reset_index()

    return daily_alerts


# ==========================================
# CORRELATION ANALYSIS
# ==========================================

def get_sensor_correlation(history):

    if history.empty:
        return pd.DataFrame()

    columns = SENSOR_COLUMNS + [
        "failure_probability"
    ]

    return history[columns].corr().round(3)


# ==========================================
# BACKEND TESTING
# ==========================================

if __name__ == "__main__":

    from pprint import pprint

    history = load_historical_data()

    print("=" * 60)
    print("PredictX Historical Analytics")
    print("=" * 60)

    print("\nHistorical Summary:")
    pprint(get_historical_summary(history))

    print("\nSensor Statistics:")
    print(get_sensor_statistics(history))

    print("\nDaily Alert Analysis:")
    print(get_daily_alerts(history))

    print("\nSensor Correlation:")
    print(get_sensor_correlation(history))
