import csv
import io
import re

from datetime import date

import numpy as np
import pandas as pd

from src.analytics.historical_analysis import (
    SENSOR_COLUMNS,
    get_sensor_statistics
)

from web.services.database_service import (
    load_machine_history,
    serialize_readings
)


METRIC_UNITS = {
    "air_temperature": "K",
    "process_temperature": "K",
    "rotational_speed": "rpm",
    "torque": "Nm",
    "tool_wear": "min",
    "failure_score": "%"
}


# ==========================================
# DATE VALIDATION
# ==========================================

def parse_date(value):

    if not value:
        return None

    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", value
    ):
        raise ValueError("Invalid date.")

    return date.fromisoformat(value)


# ==========================================
# FILTER MACHINE HISTORY
# ==========================================

def filter_history(
    machine_id="MACHINE-001",
    start="",
    end="",
    dataset="all"
):

    start_date = parse_date(start)
    end_date = parse_date(end)

    if start_date and end_date and start_date > end_date:
        raise ValueError("Start date must precede end date.")

    if not isinstance(dataset, str) or len(dataset) > 100:
        raise ValueError("Invalid dataset.")

    history = load_machine_history(machine_id).copy()

    history["timestamp"] = pd.to_datetime(
        history["timestamp"],
        utc=True,
        errors="coerce"
    )

    # Support records saved before dataset management

    keys = history.get(
        "dataset_id",
        pd.Series(index=history.index, dtype="string")
    ).astype("string")

    keys = keys.fillna("__legacy__").replace(
        "", "__legacy__"
    )

    options = []

    for key in keys.unique():

        group = history[keys == key]

        names = group.get(
            "dataset_filename",
            pd.Series(dtype="string")
        ).dropna()

        label = (
            str(names.iloc[-1])
            if len(names)
            else "Unrecorded dataset"
        )

        options.append({
            "id": str(key),
            "name": label
        })

    # Filter by dataset

    if dataset != "all":

        history = history[keys == dataset].copy()

    # Filter by UTC calendar date

    if start_date:

        history = history[
            history["timestamp"].dt.date >= start_date
        ]

    if end_date:

        history = history[
            history["timestamp"].dt.date <= end_date
        ]

    history = history.sort_values(
        ["timestamp", "id"]
    )

    return history, options


# ==========================================
# NUMERIC DATA CLEANING
# ==========================================

def clean_numeric(series):

    return pd.to_numeric(
        series,
        errors="coerce"
    ).replace(
        [np.inf, -np.inf],
        np.nan
    )


# ==========================================
# HISTORICAL ANALYTICS
# ==========================================

def get_analytics(
    machine_id="MACHINE-001",
    start="",
    end="",
    dataset="all",
    metric="air_temperature"
):

    if metric not in METRIC_UNITS:
        raise ValueError("Invalid metric.")

    history, options = filter_history(
        machine_id,
        start,
        end,
        dataset
    )

    history = history.copy()

    for column in SENSOR_COLUMNS:

        history[column] = clean_numeric(
            history[column]
        )

    probability = clean_numeric(
        history["failure_probability"]
    )

    history["failure_score"] = (
        probability.where(
            probability.between(0, 1)
        ) * 100
    )

    # Exclusive detection categories

    failure = history["failure_prediction"].eq(1)
    anomaly = history["anomaly_detected"].eq(1)

    known = (
        history["failure_prediction"].isin([0, 1]) &
        history["anomaly_detected"].isin([0, 1])
    )

    counts = {
        "normal": int(
            (known & ~failure & ~anomaly).sum()
        ),
        "failure_only": int(
            (known & failure & ~anomaly).sum()
        ),
        "anomaly_only": int(
            (known & ~failure & anomaly).sum()
        ),
        "combined": int(
            (known & failure & anomaly).sum()
        ),
        "unknown": int((~known).sum())
    }

    scores = history["failure_score"].dropna()

    summary = {
        "total": len(history),
        "flagged": (
            counts["failure_only"] +
            counts["anomaly_only"] +
            counts["combined"]
        ),
        "average_score": (
            round(float(scores.mean()), 2)
            if len(scores) else None
        ),
        "maximum_score": (
            round(float(scores.max()), 2)
            if len(scores) else None
        )
    }

    # Sensor statistics

    statistics = get_sensor_statistics(history)

    statistics = statistics.reindex(
        SENSOR_COLUMNS
    ).rename_axis("metric").reset_index()

    # Latest 200 matching readings for trend chart

    trend = history[
        ["id", "timestamp", metric]
    ].tail(200).rename(
        columns={metric: "value"}
    )

    # Histogram using ALL matching readings

    values = history[metric].dropna().to_numpy()

    histogram = []

    if len(values):

        minimum = float(values.min())
        maximum = float(values.max())

        if minimum == maximum:

            histogram.append({
                "lower": minimum,
                "upper": maximum,
                "count": len(values)
            })

        else:

            frequencies, edges = np.histogram(
                values,
                bins=10
            )

            for index, count in enumerate(frequencies):

                histogram.append({
                    "lower": float(edges[index]),
                    "upper": float(edges[index + 1]),
                    "count": int(count)
                })

    return {
        "machine_id": machine_id,
        "datasets": options,
        "metric": metric,
        "unit": METRIC_UNITS[metric],
        "summary": summary,
        "distribution": counts,
        "statistics": serialize_readings(statistics),
        "trend": serialize_readings(trend),
        "histogram": histogram
    }


# ==========================================
# CSV REPORT
# ==========================================

def export_analytics_csv(
    machine_id="MACHINE-001",
    start="",
    end="",
    dataset="all"
):

    history, _ = filter_history(
        machine_id,
        start,
        end,
        dataset
    )

    columns = [
        "id",
        "machine_id",
        "timestamp",
        "source",
        "dataset_id",
        "dataset_filename",
        "simulation_mode",
        "product_type",
        "air_temperature",
        "process_temperature",
        "rotational_speed",
        "torque",
        "tool_wear",
        "failure_probability",
        "failure_prediction",
        "anomaly_detected"
    ]

    records = serialize_readings(
        history.reindex(columns=columns)
    )

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow(columns)

    for record in records:

        values = []

        for column in columns:

            value = record.get(column)

            # Prevent CSV formula injection

            if isinstance(value, str) and (
                value.lstrip().startswith(
                    ("=", "+", "-", "@")
                )
                or value.startswith(("\t", "\r", "\n"))
            ):

                value = "'" + value

            values.append(value)

        writer.writerow(values)

    return output.getvalue()