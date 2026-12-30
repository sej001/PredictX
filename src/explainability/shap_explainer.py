import shap
import numpy as np
import pandas as pd

from functools import lru_cache
from scipy.special import expit

from src.predictions.predict import predict_machine

from src.predictions.model_runtime import (
    get_model_snapshot
)


# ==========================================
# FEATURE CONFIGURATION
# ==========================================

FEATURE_COLUMNS = [
    "Type",
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]"
]


def validate_features(data):

    missing = [
        name
        for name in FEATURE_COLUMNS
        if name not in data.columns
    ]

    if missing:

        raise ValueError(
            f"Missing required features: {missing}"
        )


# ==========================================
# SHAP EXPLAINER CACHE
# ==========================================

@lru_cache(maxsize=4)
def _cached_explainer(snapshot):

    classifier = snapshot.failure_model.named_steps[
        "classifier"
    ]

    return shap.TreeExplainer(
        classifier,
        model_output="raw",
        feature_perturbation="tree_path_dependent"
    )


def get_shap_explainer(snapshot=None):

    if snapshot is None:

        snapshot = get_model_snapshot()

    return _cached_explainer(
        snapshot
    )


# ==========================================
# PREPROCESS MACHINE DATA
# ==========================================

def prepare_machine_data(machine_data, snapshot=None):

    if snapshot is None:

        snapshot = get_model_snapshot()

    preprocessor = snapshot.failure_model.named_steps[
        "preprocessor"
    ]

    input_df = pd.DataFrame(
        [machine_data]
    )

    validate_features(input_df)

    input_df = input_df[FEATURE_COLUMNS]

    transformed_data = preprocessor.transform(
        input_df
    )

    if hasattr(transformed_data, "toarray"):

        transformed_data = transformed_data.toarray()

    feature_names = preprocessor.get_feature_names_out()

    return pd.DataFrame(
        transformed_data,
        columns=feature_names
    )


# ==========================================
# LOCAL SHAP EXPLANATION
# ==========================================

def explain_prediction(machine_data, *, snapshot=None):

    if snapshot is None:

        snapshot = get_model_snapshot()

    classifier = snapshot.failure_model.named_steps[
        "classifier"
    ]

    processed_df = prepare_machine_data(
        machine_data,
        snapshot
    )

    prediction = predict_machine(
        machine_data,
        snapshot=snapshot
    )

    explainer = get_shap_explainer(
        snapshot
    )

    explanation = explainer(
        processed_df.to_numpy()
    )

    feature_names = processed_df.columns.tolist()

    explanation.feature_names = feature_names

    shap_values = np.asarray(
        explanation.values[0]
    )

    base_value = float(
        np.asarray(
            explanation.base_values
        ).reshape(-1)[0]
    )

    # ======================================
    # FEATURE CONTRIBUTIONS
    # ======================================

    contributions = pd.DataFrame({

        "feature": feature_names,

        "feature_value":
            processed_df.iloc[0].values,

        "shap_value":
            shap_values,

        "absolute_impact":
            np.abs(shap_values)
    })

    contributions["impact"] = np.select(
        [
            contributions["shap_value"] > 0,
            contributions["shap_value"] < 0
        ],
        [
            "increases_risk",
            "decreases_risk"
        ],
        default="neutral"
    )

    contributions = contributions.sort_values(
        "absolute_impact",
        ascending=False
    ).reset_index(drop=True)

    # ======================================
    # SHAP ADDITIVITY VERIFICATION
    # ======================================

    raw_prediction = float(
        classifier.predict(
            processed_df.to_numpy(),
            output_margin=True
        )[0]
    )

    reconstructed_margin = float(
        base_value + shap_values.sum()
    )

    additivity_error = abs(
        raw_prediction - reconstructed_margin
    )

    additivity_passed = bool(
        np.isclose(
            raw_prediction,
            reconstructed_margin,
            atol=1e-4,
            rtol=1e-5
        )
    )

    reconstructed_score = float(
        expit(reconstructed_margin)
    )

    # ======================================
    # RETURN EXPLANATION
    # ======================================

    return {

        "failure_probability":
            prediction["failure_probability"],

        "failure_prediction":
            prediction["failure_prediction"],

        "anomaly_detected":
            prediction["anomaly_detected"],

        "threshold":
            float(snapshot.threshold),

        "model_version":
            snapshot.version,

        "model_dataset":
            snapshot.filename,

        "base_value":
            base_value,

        "raw_prediction":
            raw_prediction,

        "reconstructed_margin":
            reconstructed_margin,

        "reconstructed_score":
            reconstructed_score,

        "additivity_error":
            additivity_error,

        "additivity_passed":
            additivity_passed,

        "contributions":
            contributions,

        "explanation":
            explanation[0]
    }


# ==========================================
# GLOBAL FEATURE IMPORTANCE
# ==========================================

def get_global_feature_importance(
    machine_data,
    sample_size=1000,
    *,
    snapshot=None
):

    if snapshot is None:

        snapshot = get_model_snapshot()

    if (
        not isinstance(sample_size, (int, np.integer))
        or isinstance(sample_size, (bool, np.bool_))
        or sample_size <= 0
    ):

        raise ValueError(
            "Sample size must be a positive integer."
        )

    if machine_data.empty:

        raise ValueError(
            "Machine dataset cannot be empty."
        )

    validate_features(machine_data)

    preprocessor = snapshot.failure_model.named_steps[
        "preprocessor"
    ]

    input_data = machine_data[
        FEATURE_COLUMNS
    ].copy()

    # Select reproducible sample

    if len(input_data) > sample_size:

        input_data = input_data.sample(
            n=sample_size,
            random_state=42
        )

    # Transform features

    transformed_data = preprocessor.transform(
        input_data
    )

    if hasattr(transformed_data, "toarray"):

        transformed_data = transformed_data.toarray()

    feature_names = preprocessor.get_feature_names_out()

    # Calculate global SHAP values

    explainer = get_shap_explainer(
        snapshot
    )

    explanations = explainer(
        transformed_data
    )

    shap_values = np.asarray(
        explanations.values
    )

    mean_absolute_shap = np.abs(
        shap_values
    ).mean(axis=0)

    importance = pd.DataFrame({

        "feature":
            feature_names,

        "mean_absolute_shap":
            mean_absolute_shap
    })

    total_importance = importance[
        "mean_absolute_shap"
    ].sum()

    importance["importance_percent"] = (
        importance["mean_absolute_shap"]
        / total_importance * 100
        if total_importance > 0
        else 0.0
    )

    importance = importance.sort_values(
        "mean_absolute_shap",
        ascending=False
    ).reset_index(drop=True)

    return importance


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

    result = explain_prediction(
        sample_machine
    )

    print("=" * 60)
    print("PredictX - Dynamic SHAP Explainability")
    print("=" * 60)

    print("Model:", result["model_version"])

    print(
        "Failure Score:",
        f"{result['failure_probability'] * 100:.2f}%"
    )

    print("Threshold:", result["threshold"])

    print(
        "SHAP Verification:",
        result["additivity_passed"]
    )

    print("\nFeature Contributions:\n")

    print(
        result["contributions"].to_string(
            index=False
        )
    )