"""Train and evaluate a candidate. Never touch the deployed model files."""
import joblib
import numpy as np
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    accuracy_score, average_precision_score, confusion_matrix,
    precision_score, recall_score, f1_score
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.datasets.dataset_validator import REQUIRED_FEATURES, LABEL_COLUMN

MIN_NORMAL = 100
MIN_FAILURE = 30
SEED = 42


class TrainingIneligible(ValueError):
    """Dataset can be simulated, but is not suitable for supervised training."""


def eligibility_reason(metadata):
    if not metadata["has_failure_labels"]:
        return "No Machine failure labels. Simulation only."
    if (metadata["normal_label_count"] < MIN_NORMAL
            or metadata["failure_label_count"] < MIN_FAILURE):
        return f"Training requires at least {MIN_NORMAL} normal and {MIN_FAILURE} failure rows."
    return None


def prepare_training_data(frame):
    if LABEL_COLUMN not in frame:
        raise TrainingIneligible("No Machine failure labels. Simulation only.")
    # Prevent identical feature vectors from leaking into different splits.
    frame = frame[REQUIRED_FEATURES + [LABEL_COLUMN]].copy()
    duplicates = frame.duplicated(subset=REQUIRED_FEATURES + [LABEL_COLUMN])
    unique = frame.loc[~duplicates].copy()
    conflicts = unique.duplicated(subset=REQUIRED_FEATURES, keep=False)
    clean = unique.loc[~conflicts].reset_index(drop=True)
    normal = int((clean[LABEL_COLUMN] == 0).sum())
    failure = int((clean[LABEL_COLUMN] == 1).sum())
    if normal < MIN_NORMAL or failure < MIN_FAILURE:
        raise TrainingIneligible(
            f"After removing identical or conflicting feature rows, "
            f"at least {MIN_NORMAL} normal and {MIN_FAILURE} failure rows are required."
        )
    return clean, {
        "input_rows": len(frame),
        "duplicate_rows_removed": int(duplicates.sum()),
        "conflicting_rows_removed": int(conflicts.sum()),
        "usable_rows": len(clean),
        "normal_rows": normal,
        "failure_rows": failure
    }


def make_preprocessor():
    return ColumnTransformer(
        [("cat", OneHotEncoder(categories=[["H", "L", "M"]],
                               handle_unknown="ignore", sparse_output=False),
          ["Type"])],
        remainder="passthrough"
    )


def make_failure_model(scale_weight):
    from xgboost import XGBClassifier

    return Pipeline([
        ("preprocessor", make_preprocessor()),
        ("classifier", XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05,
            scale_pos_weight=scale_weight, eval_metric="logloss",
            random_state=SEED, n_jobs=2
        ))
    ])


def make_anomaly_model():
    return Pipeline([
        ("preprocessor", make_preprocessor()),
        ("classifier", IsolationForest(
            n_estimators=200, contamination=0.03,
            random_state=SEED, n_jobs=2
        ))
    ])


def classification_metrics(actual, predicted):
    matrix = confusion_matrix(actual, predicted, labels=[0, 1])
    return {
        "accuracy": float(accuracy_score(actual, predicted)),
        "precision": float(precision_score(actual, predicted, zero_division=0)),
        "recall": float(recall_score(actual, predicted, zero_division=0)),
        "f1": float(f1_score(actual, predicted, zero_division=0)),
        "confusion_matrix": matrix.tolist()
    }


def choose_threshold(actual, scores):
    # Only validation predictions are used here, never test predictions.
    options = []
    for value in np.arange(0.05, 1.0, 0.05):
        threshold = round(float(value), 2)
        predicted = (scores >= threshold).astype(int)
        metrics = classification_metrics(actual, predicted)
        options.append((metrics["f1"], metrics["recall"], threshold, metrics))
    _, _, threshold, metrics = max(options, key=lambda item: item[:3])
    return threshold, metrics


def train_candidate(frame):
    clean, data_report = prepare_training_data(frame)
    X = clean[REQUIRED_FEATURES]
    y = clean[LABEL_COLUMN]

    # 60% train, 20% validation, 20% untouched test.
    X_train, X_holdout, y_train, y_holdout = train_test_split(
        X, y, test_size=0.40, stratify=y, random_state=SEED
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_holdout, y_holdout, test_size=0.50,
        stratify=y_holdout, random_state=SEED
    )
    scale = int((y_train == 0).sum()) / int((y_train == 1).sum())

    failure_model = make_failure_model(scale)
    failure_model.fit(X_train, y_train)
    anomaly_model = make_anomaly_model()
    anomaly_model.fit(X_train.loc[y_train == 0])

    val_scores = failure_model.predict_proba(X_val)[:, 1]
    threshold, val_metrics = choose_threshold(y_val, val_scores)

    test_scores = failure_model.predict_proba(X_test)[:, 1]
    failure = (test_scores >= threshold).astype(int)
    anomaly = (anomaly_model.predict(X_test) == -1).astype(int)
    combined = np.maximum(failure, anomaly)

    def split_info(labels):
        return {"rows": len(labels), "normal": int((labels == 0).sum()),
                "failure": int((labels == 1).sum())}

    report = {
        "data": data_report,
        "split": {"train": split_info(y_train), "validation": split_info(y_val),
                  "test": split_info(y_test)},
        "threshold": threshold,
        "validation": val_metrics,
        "test": {
            "failure_prediction": classification_metrics(y_test, failure),
            "average_precision": float(average_precision_score(y_test, test_scores)),
            "anomaly_detection": classification_metrics(y_test, anomaly),
            "combined": classification_metrics(y_test, combined)
        },
        "limitations": [
            "Model scores are not calibrated probabilities.",
            "Held-out results are dataset-specific, not evidence of real-world reliability.",
            "Anomaly detection is evaluated against failure labels, not independent anomaly labels."
        ]
    }
    bundle = {
        "format_version": 1,
        "xgboost_model": failure_model,
        "isolation_model": anomaly_model,
        "threshold": threshold,
        "features": REQUIRED_FEATURES.copy(),
        "sklearn_version": sklearn.__version__,
        "joblib_version": joblib.__version__,
        "classifier_package": type(failure_model.named_steps["classifier"]).__module__
    }
    return bundle, report
