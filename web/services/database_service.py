import json

from database.db_manager import get_machine_history


def load_machine_history(machine_id=None):

    df = get_machine_history()

    if machine_id is not None:
        df = df[df["machine_id"] == machine_id]

    return df.sort_values(
        by=["timestamp", "id"],
        ascending=True
    ).reset_index(drop=True)


def serialize_readings(df):

    return json.loads(
        df.to_json(
            orient="records",
            date_format="iso"
        )
    )


def get_latest_reading(machine_id="MACHINE-001"):

    df = load_machine_history(machine_id)

    if df.empty:
        return None

    return serialize_readings(df.tail(1))[0]


def get_recent_readings(machine_id="MACHINE-001", limit=20):

    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= 1000
    ):
        raise ValueError(
            "Limit must be an integer between 1 and 1000."
        )

    df = load_machine_history(machine_id)

    return serialize_readings(df.tail(limit))


def get_machine_summary(machine_id="MACHINE-001"):

    df = load_machine_history(machine_id)

    total_readings = len(df)

    failure_mask = df["failure_prediction"] == 1
    anomaly_mask = df["anomaly_detected"] == 1

    flagged_mask = failure_mask | anomaly_mask
    combined_mask = failure_mask & anomaly_mask

    return {
        "machine_id": machine_id,
        "total_readings": total_readings,
        "normal_readings": int((~flagged_mask).sum()),
        "flagged_readings": int(flagged_mask.sum()),
        "failure_readings": int(failure_mask.sum()),
        "anomaly_readings": int(anomaly_mask.sum()),
        "combined_readings": int(combined_mask.sum()),

        "average_failure_score": (
            round(float(df["failure_probability"].mean()) * 100, 2)
            if total_readings else None
        ),

        "maximum_failure_score": (
            round(float(df["failure_probability"].max()) * 100, 2)
            if total_readings else None
        ),

        "source": "simulated"
    }