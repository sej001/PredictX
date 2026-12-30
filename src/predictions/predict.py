import pandas as pd

from src.datasets.dataset_validator import REQUIRED_FEATURES

from src.predictions.model_runtime import (
    get_model_snapshot
)


# ==========================================
# BACKWARD COMPATIBILITY
# ==========================================

def __getattr__(name):

    fields = {
        "xgb_model": "failure_model",
        "isolation_model": "isolation_model",
        "threshold": "threshold"
    }

    if name in fields:

        return getattr(
            get_model_snapshot(),
            fields[name]
        )

    raise AttributeError(name)


# ==========================================
# MACHINE FAILURE PREDICTION
# ==========================================

def predict_machine(machine_data, *, snapshot=None):

    # Retrieve the currently deployed model

    if snapshot is None:

        snapshot = get_model_snapshot()

    # Convert readings into a DataFrame

    input_df = pd.DataFrame(
        [machine_data]
    )[REQUIRED_FEATURES]

    # Predict failure risk

    failure_probability = float(
        snapshot.failure_model.predict_proba(
            input_df
        )[0][1]
    )

    # Apply active model threshold

    failure_prediction = int(
        failure_probability >= snapshot.threshold
    )

    # Detect anomalies

    anomaly_result = snapshot.isolation_model.predict(
        input_df
    )[0]

    anomaly_detected = int(
        anomaly_result == -1
    )

    # Return prediction results

    return {
        "failure_probability": round(
            failure_probability, 4
        ),

        "failure_prediction": failure_prediction,

        "anomaly_detected": anomaly_detected,

        "model_version": snapshot.version,

        "model_dataset_id": snapshot.dataset_id
    }


# ==========================================
# BACKEND TEST
# ==========================================

if __name__ == "__main__":

    sample_machine = {
        "Type": "L",
        "Air temperature [K]": 298.9,
        "Process temperature [K]": 310.2,
        "Rotational speed [rpm]": 2737,
        "Torque [Nm]": 8.8,
        "Tool wear [min]": 142
    }

    result = predict_machine(
        sample_machine
    )

    print(result)