import json


# ==========================================
# FORMAT LOCAL SHAP CONTEXT
# ==========================================

def format_local_shap_context(context):

    if not context.get("available", False):
        return "SHAP explanation is unavailable."

    prediction = context["recomputed_prediction"]

    factors = [
        item
        for item in context["feature_contributions"]
        if item["impact"] == "increases_risk"
    ]

    factors.sort(
        key=lambda item: item["shap_value"],
        reverse=True
    )

    score = prediction["failure_score_percent"]
    threshold = prediction["failure_threshold_percent"]

    failure_status = (
        "Flagged"
        if prediction["failure_detected"]
        else "Not flagged"
    )

    anomaly_status = (
        "Detected"
        if prediction["anomaly_detected"]
        else "Not detected"
    )

    lines = [
        f"Machine ID: {context['machine_id']}",
        f"Reading ID: {context['reading_id']}",
        f"Failure risk score: {score}%",
        f"Classification threshold: {threshold}%",
        f"Failure prediction: {failure_status}",
        f"Anomaly status: {anomaly_status}",
        f"Data source: {context['data_source']}",
        "",
        "Strongest risk-increasing model factors:"
    ]

    for factor in factors[:2]:

        feature = factor["feature"].split("__")[-1]

        lines.append(
            f"- {feature}: {factor['feature_value']}"
            f" | SHAP: {factor['shap_value']}"
        )

    if not factors:
        lines.append(
            "No positive SHAP contributions found."
        )

    lines.extend([
        "",
        "Interpretation:",
        "The threshold applies to the model score, "
        "not individual sensor readings.",

        "SHAP explains model behavior, "
        "not confirmed physical causes.",

        "The failure score is not a calibrated "
        "probability of failure."
    ])

    return "\n".join(lines)

# ==========================================
# FORMAT LATEST MACHINE CONTEXT
# ==========================================

def format_latest_machine_context(context):

    if not context.get("available", False):
        return "Latest machine readings are unavailable."

    readings = context["sensor_readings"]
    prediction = context["prediction"]

    failure_status = (
        "Flagged"
        if prediction["failure_detected"]
        else "Not flagged"
    )

    anomaly_status = (
        "Detected"
        if prediction["anomaly_detected"]
        else "Not detected"
    )

    lines = [
        "LATEST MACHINE STATUS",

        f"Machine ID: {context['machine_id']}",
        f"Reading ID: {context['reading_id']}",
        f"Timestamp (UTC): {context['timestamp_utc']}",
        f"Data source: {context['data_source']}",
        f"Simulation mode: {context['simulation_mode']}",

        "",
        "Current sensor readings:",

        f"- Product type: {readings['product_type']}",

        f"- Air temperature: "
        f"{readings['air_temperature_K']} K",

        f"- Process temperature: "
        f"{readings['process_temperature_K']} K",

        f"- Rotational speed: "
        f"{readings['rotational_speed_rpm']} RPM",

        f"- Torque: {readings['torque_Nm']} Nm",

        f"- Tool wear: {readings['tool_wear_min']} min",

        "",
        "Model prediction:",

        f"Failure risk score: "
        f"{prediction['failure_score_percent']}%",

        f"Failure prediction: {failure_status}",
        f"Anomaly status: {anomaly_status}",

        "",
        "The readings are simulated.",
        "The failure score is not a calibrated "
        "probability of failure.",
        "Model predictions do not confirm "
        "actual mechanical faults."
    ]

    return "\n".join(lines)

# ==========================================
# FORMAT MACHINE HEALTH CONTEXT
# ==========================================

def format_machine_health_context(context):

    if not context.get("available", False):
        return "Machine health summary is unavailable."

    summary = context["reading_summary"]
    scores = context["failure_score_summary"]
    period = context["monitoring_period"]

    lines = [
        "MACHINE HEALTH SUMMARY",

        f"Machine ID: {context['machine_id']}",
        f"Data source: {context['data_source']}",

        "",
        "Monitoring period:",

        f"- First reading (UTC): "
        f"{period['first_reading_utc']}",

        f"- Latest reading (UTC): "
        f"{period['latest_reading_utc']}",

        "",
        "Monitoring statistics:",

        f"- Total readings: "
        f"{summary['total_readings']}",

        f"- Normal readings: "
        f"{summary['normal_readings']}",

        f"- Flagged readings: "
        f"{summary['flagged_readings']}",

        f"- Failure flags: "
        f"{summary['failure_readings']}",

        f"- Anomaly flags: "
        f"{summary['anomaly_readings']}",

        f"- Normal readings percentage: "
        f"{summary['normal_reading_percentage']}%",

        f"- Flagged readings percentage: "
        f"{summary['flagged_reading_percentage']}%",

        "",
        "Failure score statistics:",

        f"- Average failure score: "
        f"{scores['average_failure_score_percent']}%",

        f"- Maximum failure score: "
        f"{scores['maximum_failure_score_percent']}%",

        "",
        "Interpretation:",

        "Failure and anomaly flags may overlap.",

        "Normal and flagged percentages describe "
        "recorded model predictions, not actual "
        "machine reliability.",

        "Failure scores are not calibrated "
        "probabilities.",

        "All observations are simulated."
    ]

    return "\n".join(lines)

# ==========================================
# FORMAT RECENT ALERT CONTEXT
# ==========================================

def format_recent_alert_context(context):

    if not context.get("available", False):
        return "Recent machine alert context is unavailable."

    summary = context["alert_summary"]
    alerts = context["recent_alerts"]

    lines = [
        "RECENT MACHINE ALERTS",

        f"Machine ID: {context['machine_id']}",
        f"Data source: {context['data_source']}",

        "",
        "Alert summary:",

        f"- Total alerts: {summary['total_alerts']}",
        f"- Critical alerts: {summary['critical_alerts']}",
        f"- Warning alerts: {summary['warning_alerts']}",
        f"- Failure alerts: {summary['failure_alerts']}",
        f"- Anomaly alerts: {summary['anomaly_alerts']}",
        f"- Combined alerts: {summary['combined_alerts']}",

        "",
        f"Recent alerts returned: "
        f"{context['recent_alert_count']}",

        ""
    ]

    if not alerts:

        lines.append("No recent alerts recorded.")

    else:

        for index, alert in enumerate(alerts, start=1):

            failure_status = (
                "Flagged"
                if alert["failure_detected"]
                else "Not flagged"
            )

            anomaly_status = (
                "Detected"
                if alert["anomaly_detected"]
                else "Not detected"
            )

            heading = (
                "Latest alert"
                if index == 1
                else f"Alert {index}"
            )

            lines.extend([
                f"{heading}:",

                f"- Reading ID: {alert['reading_id']}",

                f"- Machine ID: {alert['machine_id']}",

                f"- Timestamp (UTC): "
                f"{alert['timestamp_utc']}",

                f"- Alert type: "
                f"{alert['alert_type'].capitalize()}",

                f"- Severity: "
                f"{alert['severity'].capitalize()}",

                f"- Failure risk score: "
                f"{alert['failure_score_percent']}%",

                f"- Failure prediction: {failure_status}",

                f"- Anomaly status: {anomaly_status}",

                f"- Simulation mode: "
                f"{alert['simulation_mode']}",

                ""
            ])

    lines.extend([
        "Interpretation:",

        "Failure and anomaly alert counts may overlap.",

        "Alert severity is a software classification, "
        "not a confirmed physical machine condition.",

        "Failure scores are not calibrated probabilities.",

        "Alert resolution status is not tracked.",

        "All alerts are based on simulated observations."
    ])

    return "\n".join(lines)

# ==========================================
# FORMAT HISTORICAL ANALYTICS CONTEXT
# ==========================================

def format_historical_analytics_context(context):

    if not context.get("available", False):
        return "Historical analytics context is unavailable."

    statistics = context["sensor_statistics"]
    comparisons = context["latest_vs_historical_average"]
    daily = context["daily_alert_analysis"]
    correlations = context["correlation_analysis"]

    def readable_name(name):

        if name == "failure_probability":
            return "Failure score"

        return name.replace("_", " ").capitalize()

    def display_value(value):

        if value is None:
            return "Unavailable"

        return str(value)

    lines = [
        "HISTORICAL MACHINE ANALYTICS",

        f"Machine ID: {context['machine_id']}",
        f"Data source: {context['data_source']}",
        f"Total readings: {context['total_readings']}",
        f"Latest reading ID: {context['latest_reading_id']}",

        "",
        "Historical sensor statistics:"
    ]

    # --------------------------------------
    # SENSOR STATISTICS
    # --------------------------------------

    for sensor, stats in statistics.items():

        name = readable_name(sensor)
        unit = stats["unit"]

        lines.append(
            f"- {name} ({unit}): "
            f"Min={display_value(stats['minimum'])}, "
            f"Avg={display_value(stats['average'])}, "
            f"Max={display_value(stats['maximum'])}, "
            f"Std={display_value(stats['standard_deviation'])}"
        )

    # --------------------------------------
    # LATEST VS HISTORICAL AVERAGE
    # --------------------------------------

    lines.extend([
        "",
        "Latest readings vs historical averages:"
    ])

    for sensor, comparison in comparisons.items():

        name = readable_name(sensor)
        unit = comparison["unit"]

        status = comparison["comparison"].replace(
            "_", " "
        )

        lines.append(
            f"- {name}: "
            f"Latest={display_value(comparison['latest_value'])} {unit}, "
            f"Average={display_value(comparison['historical_average'])} {unit}, "
            f"Difference={display_value(comparison['difference'])} {unit}, "
            f"Status={status}"
        )

    # --------------------------------------
    # DAILY ALERT ANALYSIS
    # --------------------------------------

    peak_days = ", ".join(daily["peak_alert_days"])

    lines.extend([
        "",
        "Daily alert analysis:",

        f"- Total recorded days: "
        f"{daily['total_recorded_days']}",

        f"- Days returned: "
        f"{daily['returned_days']}",

        f"- Maximum daily alerts: "
        f"{daily['maximum_daily_alerts']}",

        f"- Peak alert days: "
        f"{peak_days or 'None'}",

        "",
        "Recent daily records (UTC):"
    ])

    for record in daily["recent_daily_records"]:

        lines.append(
            f"- {record['date_utc']}: "
            f"Readings={record['total_readings']}, "
            f"Failure alerts={record['failure_alerts']}, "
            f"Anomaly alerts={record['anomaly_alerts']}, "
            f"Total alerts={record['total_alerts']}"
        )

    # --------------------------------------
    # CORRELATION ANALYSIS
    # --------------------------------------

    lines.extend([
        "",
        f"Correlation method: {correlations['method']}",
        "",
        "Strongest recorded correlations:"
    ])

    for item in correlations["strongest_correlations"]:

        feature_1 = readable_name(item["feature_1"])
        feature_2 = readable_name(item["feature_2"])

        lines.append(
            f"- {feature_1} vs {feature_2}: "
            f"{display_value(item['correlation'])} "
            f"({item['direction']})"
        )

    # --------------------------------------
    # FAILURE SCORE CORRELATIONS
    # --------------------------------------

    lines.extend([
        "",
        "Sensor correlations with failure score:"
    ])

    for sensor, value in correlations[
        "failure_score_correlations"
    ].items():

        lines.append(
            f"- {readable_name(sensor)}: "
            f"{display_value(value)}"
        )

    # --------------------------------------
    # INTERPRETATION
    # --------------------------------------

    lines.extend([
        "",
        "Interpretation:",

        "All statistics describe simulated observations.",

        "Historical averages are not operating limits.",

        "Correlations do not establish causation.",

        "Failure scores are not calibrated probabilities.",

        "Failure and anomaly alert counts may overlap.",

        "Recorded observations do not represent "
        "continuous physical machine degradation."
    ])

    return "\n".join(lines)

# ==========================================
# FORMAT GLOBAL SHAP CONTEXT
# ==========================================

def format_global_shap_context(context):

    if not context.get("available", False):
        return "Global SHAP importance is unavailable."

    importance = context["feature_importance"]
    strongest = context["most_important_feature"]

    def readable_feature(name):

        return name.split("__")[-1].replace("_", " ")

    lines = [
        "GLOBAL MODEL FEATURE IMPORTANCE",

        f"Model: {context['model']}",
        f"Dataset: {context['dataset']}",
        f"Data source: {context['data_source']}",

        f"Method: "
        f"{context['method'].replace('_', ' ')}",

        f"Sample size: {context['sample_size']}",
        f"Total features: {context['feature_count']}",

        "",
        "Feature importance ranking:"
    ]

    ranked_features = sorted(
        importance,
        key=lambda item: item["importance_percent"],
        reverse=True
    )

    # --------------------------------------
    # FEATURE IMPORTANCE RANKING
    # --------------------------------------

    for rank, item in enumerate(
        ranked_features,
        start=1
    ):

        feature = readable_feature(item["feature"])

        lines.append(
            f"{rank}. {feature}: "
            f"{item['importance_percent']}%"
        )

    # --------------------------------------
    # MOST IMPORTANT FEATURE
    # --------------------------------------

    if strongest:

        lines.extend([
            "",
            "Most important feature:",

            f"- Feature: "
            f"{readable_feature(strongest['feature'])}",

            f"- Relative importance: "
            f"{strongest['importance_percent']}%"
        ])

    lines.extend([
        "",
        f"Total importance: "
        f"{context['total_importance_percent']}%",

        "",
        "Interpretation:",

        "Global importance is based on mean absolute "
        "SHAP contributions across the dataset sample.",

        "Importance percentages represent relative "
        "model importance, not failure probabilities.",

        "Global importance does not indicate whether "
        "a feature increases or decreases an individual "
        "prediction.",

        "Global importance does not establish physical "
        "causation or explain every individual prediction.",

        "The dataset is a synthetic benchmark."
    ])

    return "\n".join(lines)

# ==========================================
# MAIN CONTEXT FORMATTER
# ==========================================

def format_ai_context(prepared_context):

    if not prepared_context.get("available", False):

        return {
            "available": False,
            "formatted_text": "",
            "formatted_characters": 0
        }

    data = json.loads(
        prepared_context["context_text"]
    )

    sections = []

    # Register supported context formatters

    formatters = {
    "local_shap": format_local_shap_context,
    "latest": format_latest_machine_context,
    "health": format_machine_health_context,
    "alerts": format_recent_alert_context,
    "historical": format_historical_analytics_context,
    "global_shap": format_global_shap_context
}

    for context_type, context in data["contexts"].items():

        formatter = formatters.get(context_type)

        if formatter is not None:

            sections.append(
                formatter(context)
            )

        else:

            sections.append(
                json.dumps(
                    context,
                    ensure_ascii=False,
                    separators=(",", ":")
                )
            )

    formatted_text = "\n\n".join(sections)

    return {
        "available": True,
        "formatted_text": formatted_text,
        "formatted_characters": len(formatted_text),
        "original_characters": (
            prepared_context["context_characters"]
        )
    }