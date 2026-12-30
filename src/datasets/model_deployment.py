import json
import math
import logging

from datetime import datetime, timezone

from src.datasets.dataset_registry import DatasetRegistryError
from src.datasets.training_service import TrainingService


# ==========================================
# MODEL DEPLOYMENT SERVICE
# ==========================================

class ModelDeployment:

    def __init__(self, registry):

        self.registry = registry

        TrainingService(registry)

        with registry.connect() as db:

            db.execute("""
                CREATE TABLE IF NOT EXISTS model_deployment (

                    singleton INTEGER PRIMARY KEY
                        CHECK(singleton = 1),

                    active_dataset_id TEXT
                        REFERENCES model_training(dataset_id)
                        ON DELETE RESTRICT,

                    previous_dataset_id TEXT
                        REFERENCES model_training(dataset_id)
                        ON DELETE RESTRICT,

                    has_previous INTEGER NOT NULL DEFAULT 0
                        CHECK(has_previous IN (0, 1)),

                    changed_at TEXT
                )
            """)

            db.execute("""
                INSERT OR IGNORE INTO model_deployment (
                    singleton
                )
                VALUES (1)
            """)

    # ==========================================
    # MODEL INFORMATION
    # ==========================================

    @staticmethod
    def _describe(db, dataset_id):

        if dataset_id is None:

            from src.predictions.model_runtime import (
                get_original_threshold
            )

            return {
                "version": "original",
                "dataset_id": None,
                "filename": "Original AI4I model",
                "report": None,
                "threshold": get_original_threshold()
            }

        row = db.execute("""
            SELECT
                t.attempt_id,
                t.report,
                d.filename

            FROM model_training t

            JOIN datasets d
                ON d.id = t.dataset_id

            WHERE t.dataset_id = ?
            AND t.status = 'ready'

        """, (dataset_id,)).fetchone()

        if row is None:

            raise DatasetRegistryError(
                "Deployed model record is unavailable."
            )

        report = json.loads(
            row["report"]
        )

        return {
            "version": row["attempt_id"],
            "dataset_id": dataset_id,
            "filename": row["filename"],
            "report": report,
            "threshold": report.get("threshold")
        }

    # ==========================================
    # DEPLOYMENT SUMMARY
    # ==========================================

    def summary(self):

        with self.registry.connect() as db:

            db.execute("BEGIN")

            state = db.execute("""
                SELECT *
                FROM model_deployment
                WHERE singleton = 1
            """).fetchone()

            return {

                "active": self._describe(
                    db,
                    state["active_dataset_id"]
                ),

                "previous": self._describe(
                    db,
                    state["previous_dataset_id"]
                ) if state["has_previous"] else None,

                "can_rollback": bool(
                    state["has_previous"]
                ),

                "changed_at": state["changed_at"]
            }

    # ==========================================
    # VERIFY MODEL BEFORE DEPLOYMENT
    # ==========================================

    def _validate(self, dataset_id):

        from src.predictions.model_runtime import (
            load_snapshot
        )

        if dataset_id is None:

            snapshot = load_snapshot(
                self.registry.db_path,
                None,
                "original"
            )

        else:

            with self.registry.connect() as db:

                row = db.execute("""
                    SELECT attempt_id, report

                    FROM model_training

                    WHERE dataset_id = ?
                    AND status = 'ready'
                    AND candidate IS NOT NULL

                """, (
                    dataset_id,
                )).fetchone()

            if row is None:

                raise DatasetRegistryError(
                    "Candidate is not ready for activation."
                )

            snapshot = load_snapshot(
                self.registry.db_path,
                dataset_id,
                row["attempt_id"]
            )

            report = json.loads(
                row["report"]
            )

            if not math.isclose(
                float(report["threshold"]),
                snapshot.threshold,
                abs_tol=1e-12
            ):

                raise DatasetRegistryError(
                    "Candidate threshold does not match."
                )

        # Verify prediction and SHAP compatibility

        from src.explainability.shap_explainer import (
            explain_prediction
        )

        sample = {
            "Type": "L",
            "Air temperature [K]": 300.0,
            "Process temperature [K]": 310.0,
            "Rotational speed [rpm]": 1500,
            "Torque [Nm]": 40.0,
            "Tool wear [min]": 100
        }

        result = explain_prediction(
            sample,
            snapshot=snapshot
        )

        if (
            not result["additivity_passed"]
            or not math.isfinite(
                result["failure_probability"]
            )
        ):

            raise DatasetRegistryError(
                "Model or SHAP verification failed."
            )

        return snapshot.version

    # ==========================================
    # CHANGE ACTIVE MODEL
    # ==========================================

    def _change(self, target_id, *, rollback=False):

        if target_id is not None:

            self.registry.get_dataset(
                target_id
            )

        with self.registry.connect() as db:

            initial = dict(
                db.execute("""
                    SELECT *
                    FROM model_deployment
                    WHERE singleton = 1
                """).fetchone()
            )

        # Select rollback target

        if rollback:

            if not initial["has_previous"]:

                raise DatasetRegistryError(
                    "No previous model is available."
                )

            target_id = initial[
                "previous_dataset_id"
            ]

        # Already active

        if initial["active_dataset_id"] == target_id:

            return self.summary()

        # Validate before changing deployment

        try:

            version = self._validate(
                target_id
            )

        except DatasetRegistryError:

            raise

        except Exception as error:

            logging.getLogger(__name__).exception(
                "Model activation verification failed."
            )

            raise DatasetRegistryError(
                "Candidate verification failed. "
                "Current model is unchanged."
            ) from error

        # Update deployment atomically

        with self.registry.connect() as db:

            db.execute("BEGIN IMMEDIATE")

            state = dict(
                db.execute("""
                    SELECT *
                    FROM model_deployment
                    WHERE singleton = 1
                """).fetchone()
            )

            if state != initial:

                raise DatasetRegistryError(
                    "Model changed during review. "
                    "Refresh and try again."
                )

            if target_id is not None:

                row = db.execute("""
                    SELECT attempt_id
                    FROM model_training

                    WHERE dataset_id = ?
                    AND status = 'ready'
                    AND candidate IS NOT NULL

                """, (
                    target_id,
                )).fetchone()

                if (
                    row is None
                    or row["attempt_id"] != version
                ):

                    raise DatasetRegistryError(
                        "Candidate changed during review."
                    )

            db.execute("""
                UPDATE model_deployment

                SET active_dataset_id = ?,
                    previous_dataset_id = ?,
                    has_previous = 1,
                    changed_at = ?

                WHERE singleton = 1

            """, (
                target_id,
                state["active_dataset_id"],
                datetime.now(
                    timezone.utc
                ).isoformat()
            ))

        return self.summary()

    # ==========================================
    # ACTIVATE MODEL
    # ==========================================

    def activate(self, dataset_id):

        return self._change(
            dataset_id
        )

    # ==========================================
    # ROLLBACK MODEL
    # ==========================================

    def rollback(self):

        return self._change(
            None,
            rollback=True
        )

    # ==========================================
    # RESTORE ORIGINAL MODEL
    # ==========================================

    def restore_original(self):

        return self._change(None)