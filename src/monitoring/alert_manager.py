import pandas as pd
from database.db_manager import get_machine_history


# ==========================================
# ALERT CLASSIFICATION
# ==========================================


def classify_alert(failure, anomaly):

    if failure == 1 and anomaly == 1:
        return "combined"

    elif failure == 1:
        return "failure"

    elif anomaly == 1:
        return "anomaly"

    return "normal"


# ==========================================
# ALERT SEVERITY
# ==========================================


def classify_severity(alert_type):

    if alert_type in ["failure", "combined"]:
        return "critical"

    elif alert_type == "anomaly":
        return "warning"

    return "normal"


# ==========================================
# GET ALERT HISTORY
# ==========================================


def get_alert_history():

    history = get_machine_history()

    alerts = history[
        (history["failure_prediction"] == 1) | (history["anomaly_detected"] == 1)
    ].copy()

    alerts["alert_type"] = [
        classify_alert(failure, anomaly)
        for failure, anomaly in zip(
            alerts["failure_prediction"], alerts["anomaly_detected"]
        )
    ]

    alerts["severity"] = alerts["alert_type"].map(classify_severity)

    alerts["failure_score"] = (alerts["failure_probability"] * 100).round(2)

    return alerts.sort_values("timestamp", ascending=False)


# ==========================================
# ALERT SUMMARY
# ==========================================


def get_alert_summary(alerts=None):

    if alerts is None:
        alerts = get_alert_history()

    return {
        "total_alerts": len(alerts),
        "failure_alerts": int(alerts["failure_prediction"].sum()),
        "anomaly_alerts": int(alerts["anomaly_detected"].sum()),
        "critical_alerts": int((alerts["severity"] == "critical").sum()),
        "warning_alerts": int((alerts["severity"] == "warning").sum()),
        "combined_alerts": int((alerts["alert_type"] == "combined").sum()),
    }


# ==========================================
# TEST ALERT ENGINE
# ==========================================

if __name__ == "__main__":
    from pprint import pprint

    alerts = get_alert_history()

    print("=" * 50)
    print("PredictX Alert Center")
    print("=" * 50)

    pprint(get_alert_summary(alerts))

    print("\nRecent Alerts:\n")

    print(
        alerts[["id", "machine_id", "alert_type", "severity", "failure_score"]]
        .head(10)
        .to_string(index=False)
    )
