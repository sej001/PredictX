"""Persist candidate training status and model bundles in the dataset database."""
import io
import json
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from src.datasets.model_trainer import (
    eligibility_reason, train_candidate, TrainingIneligible
)

LOGGER = logging.getLogger(__name__)
# One trainer at a time per Flask process. No external worker is required.
_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="predictx-training")
_SUBMIT_LOCK = threading.Lock()
# An interrupted job can be retried after this period. Attempt IDs fence old workers.
STALE_SECONDS = 3600


class TrainingService:
    def __init__(self, registry):
        self.registry = registry
        with registry.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS model_training (
                    dataset_id TEXT PRIMARY KEY REFERENCES datasets(id) ON DELETE CASCADE,
                    attempt_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT,
                    report TEXT,
                    candidate BLOB,
                    updated_at REAL NOT NULL
                )
            """)

    def status(self, dataset_id):
        metadata = self.registry.get_dataset(dataset_id)
        with self.registry.connect() as db:
            row = db.execute("""
                SELECT attempt_id, status, message, report, updated_at
                FROM model_training WHERE dataset_id = ?
            """, (dataset_id,)).fetchone()

        if row is None:
            reason = eligibility_reason(metadata)
            return {"dataset_id": dataset_id,
                    "status": "skipped" if reason else "not_started",
                    "message": reason or "Candidate training has not started.",
                    "report": None, "candidate_ready": False}

        status = row["status"]
        stale = status in {"queued", "running"} and time.time() - row["updated_at"] > STALE_SECONDS
        return {
            "dataset_id": dataset_id,
            "attempt_id": row["attempt_id"],
            "status": "interrupted" if stale else status,
            "message": ("Job may have been interrupted. Request training again."
                        if stale else row["message"]),
            "report": json.loads(row["report"]) if row["report"] else None,
            "candidate_ready": status == "ready"
        }

    def request(self, dataset_id):
        metadata = self.registry.get_dataset(dataset_id)
        reason = eligibility_reason(metadata)
        if reason:
            return self.status(dataset_id)

        with _SUBMIT_LOCK:
            with self.registry.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("""
                    SELECT status, updated_at FROM model_training WHERE dataset_id = ?
                """, (dataset_id,)).fetchone()
                now = time.time()
                busy = row is not None and (
                    row["status"] == "ready" or
                    (row["status"] in {"queued", "running"}
                     and now - row["updated_at"] <= STALE_SECONDS)
                )
                if not busy:
                    attempt = uuid.uuid4().hex
                    db.execute("""
                        INSERT INTO model_training
                            (dataset_id, attempt_id, status, message, updated_at)
                        VALUES (?, ?, 'queued', ?, ?)
                        ON CONFLICT(dataset_id) DO UPDATE SET
                            attempt_id = excluded.attempt_id,
                            status = excluded.status,
                            message = excluded.message,
                            updated_at = excluded.updated_at,
                            report = NULL, candidate = NULL
                    """, (dataset_id, attempt, "Waiting for training.", now))

            if not busy:
                try:
                    _EXECUTOR.submit(self._run, dataset_id, attempt)
                except RuntimeError:
                    self._finish(dataset_id, attempt, "failed",
                                 "Training worker unavailable. Retry later.")
        return self.status(dataset_id)

    def _finish(self, dataset_id, attempt, status, message, report=None, candidate=None):
        with self.registry.connect() as db:
            db.execute("""
                UPDATE model_training SET status=?, message=?, report=?, candidate=?, updated_at=?
                WHERE dataset_id=? AND attempt_id=? AND status IN ('queued','running')
            """, (status, message, json.dumps(report, allow_nan=False) if report else None,
                  candidate, time.time(), dataset_id, attempt))

    def _run(self, dataset_id, attempt):
        try:
            with self.registry.connect() as db:
                claimed = db.execute("""
                    UPDATE model_training SET status='running', message=?, updated_at=?
                    WHERE dataset_id=? AND attempt_id=? AND status='queued'
                """, ("Training candidate models.", time.time(), dataset_id, attempt)).rowcount
            if not claimed:
                return

            frame, metadata = self.registry.load_dataframe(dataset_id)
            bundle, report = train_candidate(frame)
            bundle.update(dataset_id=dataset_id, dataset_checksum=metadata["checksum"],
                          dataset_filename=metadata["filename"], attempt_id=attempt)
            report.update(dataset_id=dataset_id, dataset_checksum=metadata["checksum"])

            # Atomic persistence: report and bundle become ready in the same transaction.
            # This is a server-generated artifact, NEVER an uploaded pickle.
            import joblib
            buffer = io.BytesIO()
            joblib.dump(bundle, buffer, compress=3)
            self._finish(dataset_id, attempt, "ready",
                         "Candidate ready for review. Deployed models are unchanged.",
                         report, buffer.getvalue())

        except TrainingIneligible as error:
            self._finish(dataset_id, attempt, "skipped", str(error))
        except Exception:
            LOGGER.exception("Candidate training failed for dataset %s", dataset_id)
            try:
                self._finish(dataset_id, attempt, "failed",
                             "Candidate training failed. Check server logs and retry.")
            except Exception:
                LOGGER.exception("Could not persist training failure.")
