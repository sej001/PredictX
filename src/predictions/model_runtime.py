import io
import math
import sqlite3
import joblib

from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from src.datasets.dataset_registry import DEFAULT_DB_PATH
from src.datasets.dataset_validator import REQUIRED_FEATURES


# ==========================================
# MODEL CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BASE_DIR / "models"


# ==========================================
# MODEL SNAPSHOT
# ==========================================

@dataclass(frozen=True, eq=False)
class ModelSnapshot:

    version: str
    dataset_id: str | None
    filename: str
    db_path: Path

    failure_model: object
    isolation_model: object

    threshold: float


# ==========================================
# DATASET DATABASE PATH
# ==========================================

def runtime_db_path():

    try:

        from flask import has_app_context, current_app

        if has_app_context():

            return Path(
                current_app.config.get(
                    "DATASET_DB_PATH",
                    DEFAULT_DB_PATH
                )
            )

    except ImportError:
        pass

    return Path(DEFAULT_DB_PATH)


def _read_connection(path):

    return closing(
        sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro",
            uri=True,
            timeout=15
        )
    )


# ==========================================
# IDENTIFY ACTIVE MODEL
# ==========================================

def _identity(path):

    if not path.exists():
        return None, "original"

    with _read_connection(path) as db:

        exists = db.execute("""
            SELECT 1
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'model_deployment'
        """).fetchone()

        if not exists:
            return None, "original"

        row = db.execute("""
            SELECT
                s.active_dataset_id,
                t.attempt_id,
                t.status
            FROM model_deployment s
            LEFT JOIN model_training t
                ON t.dataset_id = s.active_dataset_id
            WHERE s.singleton = 1
        """).fetchone()

        if row is None:
            raise RuntimeError(
                "Model deployment state is missing."
            )

        if row[0] is None:
            return None, "original"

        if row[1] is None or row[2] != "ready":
            raise RuntimeError(
                "Deployed candidate is unavailable."
            )

        return row[0], row[1]


# ==========================================
# VALIDATE MODEL COMPONENTS
# ==========================================

def _validate_models(failure, anomaly, threshold):

    if not math.isfinite(threshold) or not 0 < threshold < 1:
        raise ValueError("Invalid model threshold.")

    if not callable(getattr(failure, "predict_proba", None)):
        raise ValueError("Invalid failure classifier.")

    if not callable(getattr(anomaly, "predict", None)):
        raise ValueError("Invalid anomaly classifier.")

    if not {"preprocessor", "classifier"}.issubset(
        failure.named_steps
    ):
        raise ValueError("Incompatible failure model pipeline.")


# ==========================================
# LOAD MODEL SNAPSHOT
# ==========================================

@lru_cache(maxsize=4)
def _load_snapshot(path, dataset_id, version):

    if dataset_id is None:

        if version != "original":
            raise ValueError("Invalid original model version.")

        failure = joblib.load(
            MODEL_DIR / "xgboost_model.pkl"
        )

        anomaly = joblib.load(
            MODEL_DIR / "isolation_forest_model.pkl"
        )

        threshold = float(
            joblib.load(
                MODEL_DIR / "failure_threshold.pkl"
            )
        )

        filename = "Original AI4I model"

    else:

        with _read_connection(path) as db:

            row = db.execute("""
                SELECT
                    t.candidate,
                    d.checksum,
                    d.filename
                FROM model_training t
                JOIN datasets d
                    ON d.id = t.dataset_id
                WHERE t.dataset_id = ?
                AND t.attempt_id = ?
                AND t.status = 'ready'
            """, (
                dataset_id,
                version
            )).fetchone()

        if row is None or row[0] is None:
            raise RuntimeError(
                "Requested model version is unavailable."
            )

        bundle = joblib.load(
            io.BytesIO(row[0])
        )

        if (
            bundle.get("format_version") != 1
            or bundle.get("dataset_id") != dataset_id
            or bundle.get("attempt_id") != version
            or bundle.get("dataset_checksum") != row[1]
            or bundle.get("features") != REQUIRED_FEATURES
        ):

            raise ValueError(
                "Candidate artifact metadata does not match."
            )

        failure = bundle["xgboost_model"]
        anomaly = bundle["isolation_model"]
        threshold = float(bundle["threshold"])

        filename = row[2]

    _validate_models(
        failure,
        anomaly,
        threshold
    )

    return ModelSnapshot(
        version=version,
        dataset_id=dataset_id,
        filename=filename,
        db_path=path,
        failure_model=failure,
        isolation_model=anomaly,
        threshold=threshold
    )


# ==========================================
# GET MODEL SNAPSHOT
# ==========================================

def load_snapshot(db_path, dataset_id, version):

    return _load_snapshot(
        Path(db_path).resolve(),
        dataset_id,
        version
    )


def get_model_snapshot():

    path = runtime_db_path().resolve()

    dataset_id, version = _identity(path)

    try:

        return load_snapshot(
            path,
            dataset_id,
            version
        )

    except RuntimeError:

        newer_id, newer_version = _identity(path)

        if (newer_id, newer_version) == (dataset_id, version):
            raise

        return load_snapshot(
            path,
            newer_id,
            newer_version
        )


# ==========================================
# ORIGINAL MODEL THRESHOLD
# ==========================================

def get_original_threshold():

    try:

        value = float(
            joblib.load(
                MODEL_DIR / "failure_threshold.pkl"
            )
        )

        if math.isfinite(value) and 0 < value < 1:
            return value

        return None

    except Exception:
        return None