import json


# ==========================================
# LATEST MACHINE STATEMENTS
# ==========================================

def generate_latest_statements(context):

    if not context.get("available", False):
        return []

    prediction = context["prediction"]

    reading_id = context["reading_id"]

    score = prediction["failure_score_percent"]

    failure_status = (
        "flagged"
        if prediction["failure_detected"]
        else "not flagged"
    )

    anomaly_status = (
        "detected"
        if prediction["anomaly_detected"]
        else "not detected"
    )

    return [
        (
            f"The latest simulated reading #{reading_id} "
            f"was {failure_status} for failure."
        ),

        (
            f"The model failure score for reading "
            f"#{reading_id} is {score}%."
        ),

        (
            f"An anomaly was {anomaly_status} "
            f"for reading #{reading_id}."
        ),

        (
            "These predictions do not confirm "
            "actual mechanical conditions."
        )
    ]


# ==========================================
# LOCAL SHAP STATEMENTS
# ==========================================

def generate_local_shap_statements(context):

    if not context.get("available", False):
        return []

    prediction = context["recomputed_prediction"]

    reading_id = context["reading_id"]

    score = prediction["failure_score_percent"]

    threshold = prediction["failure_threshold_percent"]

    comparison = (
        "at or above"
        if prediction["failure_detected"]
        else "below"
    )

    statements = [
        (
            f"The recomputed failure score for reading "
            f"#{reading_id} is {score}%."
        ),

        (
            f"The recomputed model score is {comparison} "
            f"the classification threshold of {threshold}%."
        )
    ]

    factors = context["feature_contributions"]

    positive_factors = [
        factor for factor in factors
        if factor["impact"] == "increases_risk"
    ]

    positive_factors.sort(
        key=lambda factor: factor["shap_value"],
        reverse=True
    )

    for factor in positive_factors[:2]:

        feature = factor["feature"].split("__")[-1]

        value = factor["feature_value"]

        shap_value = factor["shap_value"]

        statements.append(
            f"For reading #{reading_id}, "
            f"{feature} had a value of {value} "
            f"and a positive SHAP contribution "
            f"of {shap_value}."
        )

    statements.extend([
        (
            "SHAP contributions explain model behavior, "
            "not confirmed physical causes."
        ),

        (
            "The failure score is not a calibrated "
            "probability of failure."
        ),

        "The machine observations are simulated."
    ])

    return statements

# ==========================================
# MACHINE HEALTH STATEMENTS
# ==========================================

def generate_health_statements(context):

    if not context.get("available", False):
        return []

    summary = context["reading_summary"]
    scores = context["failure_score_summary"]

    return [
        (
            f"The monitoring history contains "
            f"{summary['total_readings']} simulated readings."
        ),

        (
            f"{summary['normal_readings']} readings "
            f"were classified as normal."
        ),

        (
            f"{summary['flagged_readings']} readings "
            f"were flagged by at least one model."
        ),

        (
            f"The recorded failure flag count is "
            f"{summary['failure_readings']}."
        ),

        (
            f"The recorded anomaly flag count is "
            f"{summary['anomaly_readings']}."
        ),

        (
            f"The normal reading percentage is "
            f"{summary['normal_reading_percentage']}%."
        ),

        (
            f"The average model failure score is "
            f"{scores['average_failure_score_percent']}%."
        ),

        (
            f"The maximum recorded failure score is "
            f"{scores['maximum_failure_score_percent']}%."
        ),

        "Failure and anomaly flags may overlap.",

        (
            "Recorded prediction percentages do not "
            "represent actual machine reliability."
        )
    ]

# ==========================================
# RECENT ALERT STATEMENTS
# ==========================================

def generate_alert_statements(context):

    if not context.get("available", False):
        return []

    summary = context["alert_summary"]

    statements = [
        (
            f"The monitoring history contains "
            f"{summary['total_alerts']} simulated alerts."
        ),

        (
            f"There are {summary['critical_alerts']} "
            f"recorded critical alerts."
        ),

        (
            f"There are {summary['warning_alerts']} "
            f"recorded warning alerts."
        ),

        (
            f"There are {summary['combined_alerts']} "
            f"combined failure and anomaly alerts."
        )
    ]

    for alert in context["recent_alerts"]:

        statements.append(
            f"Reading #{alert['reading_id']} generated "
            f"a {alert['severity']} severity "
            f"{alert['alert_type']} alert with a model "
            f"failure score of "
            f"{alert['failure_score_percent']}%."
        )

    statements.extend([
        "Alert resolution status is not tracked.",

        (
            "Alert severity is a software classification, "
            "not a confirmed physical machine condition."
        ),

        "All alerts are based on simulated observations."
    ])

    return statements

# ==========================================
# HISTORICAL ANALYTICS STATEMENTS
# ==========================================

def generate_historical_statements(context):

    if not context.get("available", False):
        return []

    statements = [
        (
            f"The historical analysis contains "
            f"{context['total_readings']} simulated readings."
        )
    ]

    comparisons = context[
        "latest_vs_historical_average"
    ]

    for sensor, values in comparisons.items():

        if (
            values["latest_value"] is None
            or values["historical_average"] is None
        ):
            continue

        sensor_name = sensor.replace("_", " ")

        statements.append(
            f"The latest {sensor_name} reading is "
            f"{values['latest_value']} {values['unit']}, "
            f"compared with a historical average of "
            f"{values['historical_average']} "
            f"{values['unit']}."
        )

    correlations = context[
        "correlation_analysis"
    ]

    strongest = correlations[
        "strongest_correlations"
    ]

    if strongest:

        pair = strongest[0]

        feature_1 = pair["feature_1"].replace(
            "failure_probability", "failure score"
        ).replace("_", " ")

        feature_2 = pair["feature_2"].replace(
            "failure_probability", "failure score"
        ).replace("_", " ")

        statements.append(
            f"The strongest recorded overall correlation "
            f"is between {feature_1} and {feature_2}, "
            f"with a coefficient of "
            f"{pair['correlation']}."
        )

    score_correlations = correlations[
        "failure_score_correlations"
    ]

    valid_correlations = {
        name: value
        for name, value in score_correlations.items()
        if value is not None
    }

    if valid_correlations:

        sensor = max(
            valid_correlations,
            key=lambda name: abs(
                valid_correlations[name]
            )
        )

        sensor_name = sensor.replace("_", " ")

        statements.append(
            f"Among the recorded sensors, {sensor_name} "
            f"has the strongest absolute correlation "
            f"with the failure score, at "
            f"{valid_correlations[sensor]}."
        )

    daily = context["daily_alert_analysis"]

    statements.append(
        f"The maximum recorded daily alert count "
        f"is {daily['maximum_daily_alerts']}."
    )

    statements.extend([
        "Historical averages are not operating limits.",

        "Correlations do not establish causation.",

        (
            "Recorded observations do not represent "
            "continuous physical machine degradation."
        )
    ])

    return statements

# ==========================================
# GLOBAL SHAP STATEMENTS
# ==========================================

def generate_global_shap_statements(context):

    if not context.get("available", False):
        return []

    statements = [
        (
            f"Global SHAP importance was calculated "
            f"using {context['sample_size']} samples "
            f"from the {context['dataset']} dataset."
        )
    ]

    importance = sorted(
        context["feature_importance"],
        key=lambda item: item["importance_percent"],
        reverse=True
    )

    for rank, item in enumerate(
        importance,
        start=1
    ):

        feature = item["feature"].split(
            "__"
        )[-1].replace("_", " ")

        statements.append(
            f"{feature} ranks {rank} in global model "
            f"importance with a relative importance "
            f"of {item['importance_percent']}%."
        )

    statements.extend([
        (
            "Global SHAP importance is based on "
            "mean absolute SHAP contributions."
        ),

        (
            "Global feature importance does not indicate "
            "the direction of an individual prediction."
        ),

        (
            "Importance percentages are not "
            "failure probabilities."
        ),

        "The dataset is a synthetic benchmark."
    ])

    return statements

# ==========================================
# UNIFIED STATEMENT GENERATOR
# ==========================================

def generate_approved_statements(prepared_context):

    if not isinstance(prepared_context, dict):

        raise ValueError(
            "Prepared context must be a dictionary."
        )

    if not prepared_context.get("available", False):
        return []

    data = json.loads(
        prepared_context["context_text"]
    )

    generators = {
        "latest": generate_latest_statements,

        "local_shap": generate_local_shap_statements,

        "health": generate_health_statements,

        "alerts": generate_alert_statements,

        "historical": generate_historical_statements,

        "global_shap": generate_global_shap_statements
    }
    statements = []

    for context_type, context in data["contexts"].items():

        generator = generators.get(context_type)

        if generator is not None:

            statements.extend(
                generator(context)
            )

    # Remove duplicate statements while
    # preserving their original order.

    return list(dict.fromkeys(statements))