import json
import math
import pandas as pd
import re
from pathlib import Path
from functools import lru_cache
from itertools import combinations
from src.predictions.model_runtime import (
    get_model_snapshot
)

from src.datasets.dataset_registry import (
    DatasetRegistry
)
from database.db_manager import (
    get_filtered_history
)

from src.monitoring.alert_manager import (
    get_alert_history,
    get_alert_summary
)

from src.analytics.historical_analysis import (
    SENSOR_COLUMNS,
    get_historical_summary,
    get_sensor_statistics,
    get_daily_alerts,
    get_sensor_correlation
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
# RECENT ALERT CONTEXT
# ==========================================

def get_recent_alert_context(
    machine_id=None,
    limit=5
):

    # Validate alert limit

    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError(
            "Alert limit must be between 1 and 20."
        )

    # Verify machine history

    history = get_filtered_history(
        machine_id=machine_id
    )

    if history.empty:

        return {
            "available": False,
            "machine_id": machine_id,
            "message": "No machine history found."
        }

    # Retrieve existing alerts

    alerts = get_alert_history()

    # Filter alerts by machine

    if machine_id is not None:

        alerts = alerts[
            alerts["machine_id"] == machine_id
        ].copy()

    # Generate alert summary

    summary = get_alert_summary(alerts)

    # Sort newest alerts first

    alerts = alerts.sort_values(
        ["timestamp", "id"],
        ascending=False
    )

    # Select recent alerts

    recent_alerts = alerts.head(limit)

    alert_records = []

    for _, alert in recent_alerts.iterrows():

        alert_records.append({

            "reading_id": int(
                alert["id"]
            ),

            "machine_id": str(
                alert["machine_id"]
            ),

            "timestamp_utc": (
                alert["timestamp"].isoformat()
            ),

            "alert_type": str(
                alert["alert_type"]
            ),

            "severity": str(
                alert["severity"]
            ),

            "failure_score_percent": float(
                alert["failure_score"]
            ),

            "failure_detected": bool(
                alert["failure_prediction"] == 1
            ),

            "anomaly_detected": bool(
                alert["anomaly_detected"] == 1
            ),

            "simulation_mode": str(
                alert.get(
                    "simulation_mode",
                    "unknown"
                )
            )

        })

    # Build structured alert context

    context = {

        "available": True,

        "machine_id": (
            machine_id
            if machine_id is not None
            else "all"
        ),

        "data_source": "simulated",

        "alert_summary": {

            "total_alerts": int(
                summary["total_alerts"]
            ),

            "critical_alerts": int(
                summary["critical_alerts"]
            ),

            "warning_alerts": int(
                summary["warning_alerts"]
            ),

            "failure_alerts": int(
                summary["failure_alerts"]
            ),

            "anomaly_alerts": int(
                summary["anomaly_alerts"]
            ),

            "combined_alerts": int(
                summary["combined_alerts"]
            )

        },

        "recent_alert_count": len(
            alert_records
        ),

        "recent_alerts": alert_records,

        "latest_alert": (
            alert_records[0]
            if alert_records
            else None
        ),

        "data_notice": (
            "Alerts are generated from model "
            "predictions on simulated data. "
            "Failure and anomaly counts may overlap. "
            "Alert severity is a software classification, "
            "not a confirmed physical machine condition. "
            "Alert resolution status is not tracked."
        )

    }

    return context


# ==========================================
# HISTORICAL ANALYTICS CONTEXT
# ==========================================

def get_historical_analytics_context(
    machine_id=None,
    daily_limit=7,
    correlation_limit=5
):

    # Validate context limits

    if type(daily_limit) is not int or not 1 <= daily_limit <= 30:
        raise ValueError(
            "Daily limit must be between 1 and 30."
        )

    if type(correlation_limit) is not int or not 1 <= correlation_limit <= 15:
        raise ValueError(
            "Correlation limit must be between 1 and 15."
        )

    # Retrieve machine history

    history = get_filtered_history(
        machine_id=machine_id
    )

    if history.empty:

        return {
            "available": False,
            "machine_id": machine_id,
            "message": "No historical data found."
        }

    history = history.sort_values(
        ["timestamp", "id"]
    )

    latest = history.iloc[-1]

    # ======================================
    # SENSOR CONFIGURATION
    # ======================================

    sensor_units = {
        "air_temperature": "K",
        "process_temperature": "K",
        "rotational_speed": "RPM",
        "torque": "Nm",
        "tool_wear": "min"
    }

    # ======================================
    # SENSOR STATISTICS
    # ======================================

    statistics = get_sensor_statistics(
        history
    )

    sensor_context = {}

    for sensor in SENSOR_COLUMNS:

        values = statistics.loc[sensor]

        sensor_context[sensor] = {

            "unit": sensor_units[sensor],

            "minimum": safe_number(
                values["minimum"]
            ),

            "average": safe_number(
                values["average"]
            ),

            "maximum": safe_number(
                values["maximum"]
            ),

            "standard_deviation": safe_number(
                values["standard_deviation"]
            )

        }

    # ======================================
    # LATEST VS HISTORICAL AVERAGE
    # ======================================

    comparison_context = {}

    for sensor in SENSOR_COLUMNS:

        latest_value = safe_number(
            latest[sensor]
        )

        average_value = (
            sensor_context[sensor]["average"]
        )

        if latest_value is None or average_value is None:

            difference = None
            comparison = "unavailable"

        else:

            difference = round(
                latest_value - average_value,
                2
            )

            if difference > 0:
                comparison = "above_average"

            elif difference < 0:
                comparison = "below_average"

            else:
                comparison = "equal_to_average"

        comparison_context[sensor] = {

            "unit": sensor_units[sensor],

            "latest_value": latest_value,

            "historical_average": average_value,

            "difference": difference,

            "comparison": comparison

        }

    # ======================================
    # DAILY ALERT ANALYSIS
    # ======================================

    daily_data = get_daily_alerts(
        history
    ).sort_values("date")

    daily_records = []

    for _, row in daily_data.tail(
        daily_limit
    ).iterrows():

        daily_records.append({

            "date_utc": str(
                row["date"]
            ),

            "total_readings": int(
                row["total_readings"]
            ),

            "failure_alerts": int(
                row["failure_alerts"]
            ),

            "anomaly_alerts": int(
                row["anomaly_alerts"]
            ),

            "total_alerts": int(
                row["total_alerts"]
            )

        })

    # Identify dates with maximum alerts

    maximum_daily_alerts = int(
        daily_data["total_alerts"].max()
    )

    peak_alert_days = []

    if maximum_daily_alerts > 0:

        peak_rows = daily_data[
            daily_data["total_alerts"]
            == maximum_daily_alerts
        ]

        peak_alert_days = [
            str(date)
            for date in peak_rows["date"]
        ]

    # ======================================
    # CORRELATION ANALYSIS
    # ======================================

    correlation = get_sensor_correlation(
        history
    )

    correlation_records = []

    # Unique pairs without diagonal values

    for feature_1, feature_2 in combinations(
        correlation.columns,
        2
    ):

        coefficient = safe_number(
            correlation.loc[
                feature_1,
                feature_2
            ],
            decimals=3
        )

        if coefficient is None:
            continue

        if coefficient > 0:
            direction = "positive"

        elif coefficient < 0:
            direction = "negative"

        else:
            direction = "zero"

        correlation_records.append({

            "feature_1": feature_1,

            "feature_2": feature_2,

            "correlation": coefficient,

            "direction": direction

        })

    # Sort by absolute correlation strength

    correlation_records.sort(

        key=lambda item: abs(
            item["correlation"]
        ),

        reverse=True

    )

    # Failure score correlations

    failure_score_correlations = {}

    for sensor in SENSOR_COLUMNS:

        failure_score_correlations[sensor] = (
            safe_number(
                correlation.loc[
                    sensor,
                    "failure_probability"
                ],
                decimals=3
            )
        )

    # ======================================
    # BUILD HISTORICAL CONTEXT
    # ======================================

    return {

        "available": True,

        "machine_id": (
            machine_id
            if machine_id is not None
            else "all"
        ),

        "data_source": "simulated",

        "total_readings": len(history),

        "latest_reading_id": int(
            latest["id"]
        ),

        "sensor_statistics": sensor_context,

        "latest_vs_historical_average": (
            comparison_context
        ),

        "daily_alert_analysis": {

            "total_recorded_days": len(
                daily_data
            ),

            "returned_days": len(
                daily_records
            ),

            "maximum_daily_alerts": (
                maximum_daily_alerts
            ),

            "peak_alert_days": peak_alert_days,

            "recent_daily_records": (
                daily_records
            )

        },

        "correlation_analysis": {

            "method": "Pearson",

            "strongest_correlations": (
                correlation_records[
                    :correlation_limit
                ]
            ),

            "failure_score_correlations": (
                failure_score_correlations
            )

        },

        "data_notice": (
            "Statistics describe simulated observations. "
            "Historical averages are not operating limits. "
            "Correlations do not establish causation. "
            "Failure scores are not calibrated probabilities. "
            "Failure and anomaly counts may overlap. "
            "Recorded observations do not represent "
            "continuous physical machine degradation."
        )

    }


# ==========================================
# JSON SAFE NUMBER CONVERSION
# ==========================================

def safe_number(value, decimals=2):

    try:

        number = float(value)

        if not math.isfinite(number):
            return None

        return round(number, decimals)

    except (TypeError, ValueError):

        return None


# ==========================================
# LOCAL SHAP EXPLANATION CONTEXT
# ==========================================

def get_shap_explanation_context(
    machine_id=None,
    reading_id=None
):

    # Retrieve machine history

    history = get_filtered_history(
        machine_id=machine_id
    )

    if history.empty:

        return {
            "available": False,
            "machine_id": machine_id,
            "message": "No machine history found."
        }

    # Select latest or specific reading

    if reading_id is not None:

        history = history[
            history["id"] == reading_id
        ]

        if history.empty:

            return {
                "available": False,
                "machine_id": machine_id,
                "reading_id": reading_id,
                "message": "Requested reading not found."
            }

    reading = history.sort_values(
        ["timestamp", "id"]
    ).iloc[-1]

    # Reconstruct original model input

    machine_data = {

        "Type": str(
            reading["product_type"]
        ),

        "Air temperature [K]": float(
            reading["air_temperature"]
        ),

        "Process temperature [K]": float(
            reading["process_temperature"]
        ),

        "Rotational speed [rpm]": int(
            reading["rotational_speed"]
        ),

        "Torque [Nm]": float(
            reading["torque"]
        ),

        "Tool wear [min]": int(
            reading["tool_wear"]
        )

    }

    # Reuse existing SHAP implementation

    from src.explainability.shap_explainer import (
        explain_prediction
    )

    result = explain_prediction(
        machine_data
    )


    # ======================================
    # FEATURE CONTRIBUTIONS
    # ======================================

    contributions = result[
        "contributions"
    ]

    feature_records = []

    for _, row in contributions.iterrows():

        feature_records.append({

            "feature": str(
                row["feature"]
            ),

            "feature_value": safe_number(
                row["feature_value"],
                decimals=4
            ),

            "shap_value": safe_number(
                row["shap_value"],
                decimals=6
            ),

            "absolute_impact": safe_number(
                row["absolute_impact"],
                decimals=6
            ),

            "impact": str(
                row["impact"]
            )

        })

    # Identify positive and negative factors

    increasing_factors = [

        item for item in feature_records

        if item["impact"] == "increases_risk"

    ]

    decreasing_factors = [

        item for item in feature_records

        if item["impact"] == "decreases_risk"

    ]

    # ======================================
    # STORED VS RECOMPUTED PREDICTIONS
    # ======================================

    stored_score = round(
        float(
            reading["failure_probability"]
        ) * 100,
        2
    )

    recomputed_score = round(
        float(
            result["failure_probability"]
        ) * 100,
        2
    )

    stored_failure = bool(
        reading["failure_prediction"] == 1
    )

    stored_anomaly = bool(
        reading["anomaly_detected"] == 1
    )

    recomputed_failure = bool(
        result["failure_prediction"] == 1
    )

    recomputed_anomaly = bool(
        result["anomaly_detected"] == 1
    )

    prediction_matches = (

        math.isclose(
            stored_score,
            recomputed_score,
            abs_tol=0.01,
            rel_tol=0
        )

        and stored_failure == recomputed_failure

        and stored_anomaly == recomputed_anomaly

    )

    # ======================================
    # BUILD SHAP CONTEXT
    # ======================================

    return {

        "available": True,

        "machine_id": str(
            reading["machine_id"]
        ),

        "reading_id": int(
            reading["id"]
        ),

        "timestamp_utc": (
            reading["timestamp"].isoformat()
        ),

        "data_source": str(
            reading["source"]
        ),

        "simulation_mode": str(
            reading.get(
                "simulation_mode",
                "unknown"
            )
        ),

        "model": "XGBoost",
        "model_version": result["model_version"],

        "model_dataset": result["model_dataset"],

        "stored_model_version": (
        str(reading["model_version"])
        if pd.notna(reading.get("model_version"))
        else None
        ),

        "stored_model_dataset_id": (
        str(reading["model_dataset_id"])
        if pd.notna(reading.get("model_dataset_id"))
        else None
        ),

        "explanation_method": "TreeSHAP",

        "explanation_scale": "raw_log_odds",

        "stored_prediction": {

            "failure_score_percent": stored_score,

            "failure_detected": stored_failure,

            "anomaly_detected": stored_anomaly

        },

        "recomputed_prediction": {

            "failure_score_percent": recomputed_score,

            "failure_threshold_percent": round(
                float(result["threshold"]) * 100,
                2
            ),

            "failure_detected": recomputed_failure,

            "anomaly_detected": recomputed_anomaly

        },

        "stored_and_recomputed_match": (
            prediction_matches
        ),

        "shap_verification": {

            "base_value": safe_number(
                result["base_value"],
                decimals=8
            ),

            "raw_prediction": safe_number(
                result["raw_prediction"],
                decimals=8
            ),

            "reconstructed_margin": safe_number(
                result["reconstructed_margin"],
                decimals=8
            ),

            "reconstructed_score_percent": (
                safe_number(
                    result["reconstructed_score"] * 100,
                    decimals=4
                )
            ),

            "additivity_error": safe_number(
                result["additivity_error"],
                decimals=10
            ),

            "additivity_passed": bool(
                result["additivity_passed"]
            )

        },

        "feature_count": len(
            feature_records
        ),

        "feature_contributions": feature_records,

        "strongest_risk_increasing_factor": (

            increasing_factors[0]

            if increasing_factors

            else None

        ),

        "strongest_risk_decreasing_factor": (

            decreasing_factors[0]

            if decreasing_factors

            else None

        ),

        "data_notice": (
            "SHAP explains the recomputed XGBoost "
            f"prediction using the deployed model "
            f"({result['model_dataset']}). "
            "The stored reading may come from another model version. "
            "Matching scores do not establish matching model versions. "
            "SHAP values are contributions to raw log-odds, "
            "not percentage-point changes. "
            "SHAP does not explain Isolation Forest "
            "anomaly detection. "
            "Contributions do not establish physical "
            "causes or confirmed mechanical faults. "
            "Failure scores are not calibrated probabilities. "
            "PredictX uses simulated observations."
        )

    }


# ==========================================
# GLOBAL SHAP IMPORTANCE CONTEXT
# ==========================================

@lru_cache(maxsize=4)
def _load_global_shap_importance(
    sample_size,
    snapshot
):

    from src.explainability.shap_explainer import (
        get_global_feature_importance
    )

    # Load source dataset of the deployed model

    if snapshot.dataset_id is None:

        base_dir = Path(
            __file__
        ).resolve().parents[2]

        dataset_path = (
            base_dir
            / "data"
            / "raw"
            / "ai4i2020.csv"
        )

        dataset = pd.read_csv(
            dataset_path
        )

    else:

        registry = DatasetRegistry(
            db_path=snapshot.db_path
        )

        dataset, _ = registry.load_dataframe(
            snapshot.dataset_id
        )

    # Calculate global importance using active model

    importance = get_global_feature_importance(
        dataset,
        sample_size=sample_size,
        snapshot=snapshot
    )

    return importance, min(
        sample_size,
        len(dataset)
    )
def get_global_shap_context(
    sample_size=1000
):

    # Validate sample size

    if (
        type(sample_size) is not int
        or not 1 <= sample_size <= 1000
    ):

        raise ValueError(
            "Sample size must be between 1 and 1000."
        )

    # Retrieve cached global importance

    snapshot = get_model_snapshot()

    importance, actual_sample_size = (
    _load_global_shap_importance(
        sample_size,
        snapshot
    )
)

    feature_records = []

    for _, row in importance.iterrows():

        feature_records.append({

            "feature": str(
                row["feature"]
            ),

            "mean_absolute_shap": safe_number(
                row["mean_absolute_shap"],
                decimals=6
            ),

            "importance_percent": safe_number(
                row["importance_percent"],
                decimals=4
            )

        })

    return {

        "available": True,

        "model": "XGBoost",

        "model_version": snapshot.version,

        "dataset": (
        "AI4I 2020"
            if snapshot.dataset_id is None
            else snapshot.filename
            ),

        "data_source": (
        "synthetic_benchmark"
            if snapshot.dataset_id is None
            else "registered_csv"
            ),

        "method": "mean_absolute_shap",

        "sample_size": actual_sample_size,

        "feature_count": len(
            feature_records
        ),

        "feature_importance": feature_records,

        "most_important_feature": (

            feature_records[0]

            if feature_records

            else None

        ),

        "total_importance_percent": safe_number(

            importance[
                "importance_percent"
            ].sum(),

            decimals=4

        ),

        "data_notice": (
            "Global importance describes average "
            "absolute SHAP contributions across a "
            "sample of the deployed model's source dataset. "
            "Importance percentages are relative model "
            "importance, not failure probabilities. "
            "Global importance does not establish "
            "physical causation or explain every "
            "individual prediction."
        )

    }

# ==========================================
# UNIFIED CONTEXT BUILDER
# ==========================================

def build_machine_context(
    machine_id="MACHINE-001",
    context_types=None,
    reading_id=None
):

    # Default context selection

    if context_types is None:
        context_types = ["latest"]

    # Available context providers

    providers = {

        "latest": lambda: get_latest_machine_context(
            machine_id=machine_id
        ),

        "health": lambda: get_machine_health_context(
            machine_id=machine_id
        ),

        "alerts": lambda: get_recent_alert_context(
            machine_id=machine_id,
            limit=3
        ),

        "historical": lambda: get_historical_analytics_context(
            machine_id=machine_id,
            daily_limit=3,
            correlation_limit=3
        ),

        "local_shap": lambda: get_shap_explanation_context(
            machine_id=machine_id,
            reading_id=reading_id
        ),

        "global_shap": lambda: get_global_shap_context(
            sample_size=1000
        )
    }

    # Validate requested context types

    if not isinstance(context_types, (list, tuple)):
        raise ValueError(
            "Context types must be a list or tuple."
        )

    for context_type in context_types:

        if context_type not in providers:

            raise ValueError(
                f"Unknown context type: {context_type}"
            )

    # Remove duplicate context requests

    context_types = list(
        dict.fromkeys(context_types)
    )

    # Build unified context

    context = {

        "project": "PredictX",

        "machine_id": machine_id,

        "requested_reading_id": reading_id,

        "context_types": context_types,

        "data_source": "simulated",

        "contexts": {}
    }

    # Retrieve requested information

    for context_type in context_types:

        context["contexts"][context_type] = (
            providers[context_type]()
        )

    # Count available contexts

    context["available_context_count"] = sum(
        bool(item.get("available", False))
        for item in context["contexts"].values()
    )

    context["available"] = (
        context["available_context_count"] > 0
    )

    return context

# ==========================================
# QUESTION-BASED CONTEXT SELECTION
# ==========================================

def select_context_types(question):

    if not isinstance(question, str):
        raise ValueError("Question must be a string.")

    question = question.strip().lower()

    if not question:
        raise ValueError("Question cannot be empty.")

    keyword_mapping = {

        "latest": [
            "current",
            "latest",
            "right now",
            "machine status",
            "live",
            "current reading",
            "वर्तमान",
            "現在"
        ],

        "health": [
            "health",
            "summary",
            "how many failures",
            "total readings",
            "failure count",
            "overall status",
            "स्वास्थ्य",
            "稼働状況"
        ],

        "alerts": [
            "alert",
            "warning",
            "critical",
            "recent failures",
            "notification",
            "चेतावनी",
            "アラート"
        ],

        "historical": [
            "history",
            "historical",
            "trend",
            "average",
            "compare",
            "correlation",
            "statistics",
            "इतिहास",
            "履歴"
        ],

        "local_shap": [
            "why",
            "explain",
            "reason",
            "contribution",
            "reading #",
            "local shap",
            "क्यों",
            "なぜ"
        ],

        "global_shap": [
            "feature importance",
            "important feature",
            "global shap",
            "most important",
            "model importance",
            "重要度"
        ]
    }

    selected_contexts = []

    # Identify relevant context types

    for context_type, keywords in keyword_mapping.items():

        if any(
            keyword in question
            for keyword in keywords
        ):

            selected_contexts.append(context_type)

    # Default context

    if not selected_contexts:

        selected_contexts = ["latest"]

    return selected_contexts

# ==========================================
  # CONTEXT SIZE OPTIMIZATION
# ==========================================

def optimize_machine_context(context):

    if not isinstance(context, dict):
        raise ValueError("Context must be a dictionary.")

    optimized = {
        "project": context["project"],
        "machine_id": context["machine_id"],
        "requested_reading_id": context["requested_reading_id"],
        "available": context["available"],
        "data_source": "simulated",
        "contexts": {}
    }

    for context_type, data in context["contexts"].items():

        # Preserve unavailable context messages

        if not data.get("available", False):

            optimized["contexts"][context_type] = data
            continue

        # Copy context without modifying original

        compact = data.copy()

        # Optimize local SHAP context

        if context_type == "local_shap":

            compact["feature_contributions"] = [

                {
                    "feature": item["feature"],
                    "feature_value": item["feature_value"],
                    "shap_value": item["shap_value"],
                    "impact": item["impact"]
                }

                for item in data["feature_contributions"]
            ]

            compact["shap_verification"] = {

                "additivity_passed": data[
                    "shap_verification"
                ]["additivity_passed"]
            }

        # Optimize global SHAP context

        elif context_type == "global_shap":

            compact["feature_importance"] = [

                {
                    "feature": item["feature"],
                    "importance_percent": item[
                        "importance_percent"
                    ]
                }

                for item in data["feature_importance"]
            ]

        # Optimize recent alerts

        elif context_type == "alerts":

            # Latest alert is already included
            # in the recent alerts list

            if compact.get("recent_alerts"):
                compact.pop("latest_alert", None)

        optimized["contexts"][context_type] = compact

    return optimized

# ==========================================
# CONTEXT OPTIMIZATION STATISTICS
# ==========================================

def get_context_optimization_stats(context):

    optimized = optimize_machine_context(context)

    original_json = json.dumps(
        context,
        ensure_ascii=False,
        allow_nan=False
    )

    optimized_json = json.dumps(
        optimized,
        ensure_ascii=False,
        allow_nan=False
    )

    original_size = len(original_json)
    optimized_size = len(optimized_json)

    saved_characters = (
        original_size - optimized_size
    )

    reduction_percentage = round(
        saved_characters / original_size * 100,
        2
    )

    return {

        "original_characters": original_size,

        "optimized_characters": optimized_size,

        "saved_characters": saved_characters,

        "reduction_percentage": reduction_percentage,

        "original_context_count": len(
            context["contexts"]
        ),

        "optimized_context_count": len(
            optimized["contexts"]
        )
    }

# ==========================================
# PREPARE AI CONTEXT
# ==========================================

def prepare_ai_context(
    question,
    machine_id="MACHINE-001"
):

    # Retrieve question-specific context

    context = build_question_context(
        question=question,
        machine_id=machine_id
    )

    # Optimize and serialize context

    serialized_context = serialize_machine_context(
        context,
        optimize=True
    )

    return {

        "question": question,

        "machine_id": machine_id,

        "reading_id": context[
            "requested_reading_id"
        ],

        "context_types": context[
            "context_types"
        ],

        "available": context["available"],

        "context_text": serialized_context,

        "context_characters": len(
            serialized_context
        )
    }

# ==========================================
# CONTEXT SERIALIZATION
# ==========================================

def serialize_machine_context(
    context,
    optimize=True
):

    if not isinstance(context, dict):
        raise ValueError(
            "Context must be a dictionary."
        )

    # Apply context optimization

    if optimize:
        context = optimize_machine_context(
            context
        )

    # Convert dictionary into compact JSON

    serialized_context = json.dumps(
        context,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":")
    )

    return serialized_context

# ==========================================
# CONTEXT ENGINE TEST
# ==========================================

if __name__ == "__main__":
    print("\nHistorical Analytics Context:\n")

    historical_context = (
        get_historical_analytics_context(
            machine_id="MACHINE-001"
        )
    )

    print(
        json.dumps(
            historical_context,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )
    )

    print("\nUnknown Machine Historical Test:\n")

    print(
        json.dumps(
            get_historical_analytics_context(
                machine_id="MACHINE-999"
            ),
            indent=4
        )
    )

    print("\nHistorical Context Limit Test:\n")

    limited_context = (
        get_historical_analytics_context(
            machine_id="MACHINE-001",
            daily_limit=2,
            correlation_limit=3
        )
    )

    print(
        "Returned days:",
        limited_context[
            "daily_alert_analysis"
        ]["returned_days"]
    )

    print(
        "Returned correlations:",
        len(
            limited_context[
                "correlation_analysis"
            ]["strongest_correlations"]
        )
    )

    print(
        "Total historical readings:",
        limited_context["total_readings"]
    )
    print("\nRecent Alert Context:\n")

    alert_context = get_recent_alert_context(
        machine_id="MACHINE-001",
        limit=5
    )

    print(
        json.dumps(
            alert_context,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nUnknown Machine Alert Test:\n")

    print(
        json.dumps(
            get_recent_alert_context(
                machine_id="MACHINE-999"
            ),
            indent=4
        )
    )

    print("\nAlert Limit Test:\n")

    limited_context = get_recent_alert_context(
        machine_id="MACHINE-001",
        limit=2
    )

    print(
        "Returned alerts:",
        limited_context["recent_alert_count"]
    )

    print(
        "Total alerts:",
        limited_context["alert_summary"]["total_alerts"]
    )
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

# ==========================================
# READING ID EXTRACTION
# ==========================================

def extract_reading_id(question):

    if not isinstance(question, str):
        raise ValueError("Question must be a string.")

    patterns = [

        r"\breading\s*(?:id\s*)?#?\s*(\d+)\b",

        r"#\s*(\d+)\b",

        r"रीडिंग\s*#?\s*(\d+)",

        r"読み取り\s*#?\s*(\d+)"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            question,
            flags=re.IGNORECASE
        )

        if match:
            return int(match.group(1))

    return None

    # ======================================
    # LOCAL SHAP CONTEXT TEST
    # ======================================

    print("\nLatest SHAP Explanation Context:\n")

    shap_context = get_shap_explanation_context(
        machine_id="MACHINE-001"
    )

    print(
        json.dumps(
            shap_context,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )
    )

# ==========================================
# QUESTION-BASED CONTEXT BUILDER
# ==========================================

def build_question_context(
    question,
    machine_id="MACHINE-001"
):

    # Select relevant context types

    context_types = select_context_types(
        question
    )

    # Extract requested reading ID

    reading_id = extract_reading_id(
        question
    )

    # Include local explanation when a
    # specific reading is requested

    if reading_id is not None:

        if "local_shap" not in context_types:
            context_types.append("local_shap")

    # Retrieve relevant machine context

    context = build_machine_context(
        machine_id=machine_id,
        context_types=context_types,
        reading_id=reading_id
    )

    return context

    # ======================================
    # SELECTED READING TEST
    # ======================================

    print("\nSelected Reading SHAP Test:\n")

    selected_context = get_shap_explanation_context(
        machine_id="MACHINE-001",
        reading_id=46
    )

    print(
        json.dumps(
            selected_context,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )
    )

    # ======================================
    # UNKNOWN READING TEST
    # ======================================

    print("\nUnknown Reading SHAP Test:\n")

    print(
        json.dumps(
            get_shap_explanation_context(
                machine_id="MACHINE-001",
                reading_id=-1
            ),
            indent=4
        )
    )

    print("\nUnknown Machine SHAP Test:\n")

    print(
        json.dumps(
            get_shap_explanation_context(
                machine_id="MACHINE-999"
            ),
            indent=4
        )
    )

    # ======================================
    # GLOBAL SHAP CONTEXT TEST
    # ======================================

    print("\nGlobal SHAP Context:\n")

    global_context = get_global_shap_context(
        sample_size=1000
    )

    print(
        json.dumps(
            global_context,
            indent=4,
            ensure_ascii=False,
            allow_nan=False
        )
    )

    # ======================================
    # CACHE TEST
    # ======================================

    print("\nGlobal SHAP Cache Test:\n")

    _load_global_shap_importance.cache_clear()

    get_global_shap_context(
        sample_size=1000
    )

    get_global_shap_context(
        sample_size=1000
    )

    print(
        _load_global_shap_importance.cache_info()
    )


    print("\n" + "=" * 60)

