import math
from numbers import Real

from src.predictions.predict import predict_machine


REQUIRED_FEATURES = [
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]"
]


def validate_machine_data(machine_data):

    if not isinstance(machine_data, dict):
        raise ValueError("Machine data must be a dictionary.")

    missing_features = [
        feature for feature in REQUIRED_FEATURES
        if feature not in machine_data
    ]

    if missing_features:
        raise ValueError(
            f"Missing features: {', '.join(missing_features)}"
        )

    if machine_data["Type"] not in ["L", "M", "H"]:
        raise ValueError("Invalid product type.")

    for feature in REQUIRED_FEATURES[1:]:

        value = machine_data[feature]

        if (
            isinstance(value, bool)
            or not isinstance(value, Real)
            or not math.isfinite(value)
        ):
            raise ValueError(
                f"{feature} must be a finite numeric value."
            )

        if value < 0:
            raise ValueError(
                f"{feature} cannot be negative."
            )

    return {
        feature: machine_data[feature]
        for feature in REQUIRED_FEATURES
    }


def get_machine_prediction(machine_data):

    validated_data = validate_machine_data(machine_data)

    result = predict_machine(validated_data)

    failure = bool(result["failure_prediction"])
    anomaly = bool(result["anomaly_detected"])

    if failure and anomaly:
        status = "critical"

    elif failure:
        status = "critical"

    elif anomaly:
        status = "warning"

    else:
        status = "normal"

    return {
        "success": True,
        "failure_probability": float(
            result["failure_probability"]
        ),
        "failure_score_percent": round(
            result["failure_probability"] * 100, 2
        ),
        "failure_prediction": int(failure),
        "anomaly_detected": int(anomaly),
        "status": status,
        "source": "simulated"
    }