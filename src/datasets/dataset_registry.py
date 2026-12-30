import hashlib
import json
import sqlite3
import uuid

from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path

from src.datasets.dataset_validator import (
    validate_dataset_csv
)


# ==========================================
# DATASET REGISTRY CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_DB_PATH = (
    BASE_DIR / "database" / "datasets.db"
)

DEFAULT_DATASET_PATH = (
    BASE_DIR / "data" / "raw" / "ai4i2020.csv"
)

BUILTIN_ID = "builtin-ai4i2020"

MAX_UPLOADED_DATASETS = 20


# ==========================================
# CUSTOM EXCEPTIONS
# ==========================================

class DatasetRegistryError(ValueError):
    pass


class DatasetNotFoundError(DatasetRegistryError):
    pass


# ==========================================
# DATASET REGISTRY
# ==========================================

class DatasetRegistry:

    def __init__(
        self,
        db_path=DEFAULT_DB_PATH,
        builtin_path=DEFAULT_DATASET_PATH
    ):

        self.db_path = Path(db_path)

        self.builtin_path = Path(builtin_path)

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.initialize()


    # ==========================================
    # DATABASE CONNECTION
    # ==========================================

    @contextmanager
    def connect(self):

        with closing(
            sqlite3.connect(
                self.db_path,
                timeout=15
            )
        ) as connection:

            connection.row_factory = sqlite3.Row

            connection.execute(
                "PRAGMA foreign_keys = ON"
            )

            with connection:

                yield connection


    # ==========================================
    # INITIALIZE DATABASE
    # ==========================================

    def initialize(self):

        with self.connect() as connection:

            connection.execute("BEGIN IMMEDIATE")

            connection.execute("""
                CREATE TABLE IF NOT EXISTS datasets (

                    id TEXT PRIMARY KEY,

                    filename TEXT NOT NULL,

                    checksum TEXT NOT NULL UNIQUE,

                    content BLOB NOT NULL,

                    summary TEXT NOT NULL,

                    created_at TEXT NOT NULL,

                    is_builtin INTEGER NOT NULL
                        CHECK(is_builtin IN (0, 1))

                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS dataset_state (

                    singleton INTEGER PRIMARY KEY
                        CHECK(singleton = 1),

                    active_dataset_id TEXT NOT NULL
                        REFERENCES datasets(id)

                )
            """)

            exists = connection.execute(

                "SELECT 1 FROM datasets WHERE id = ?",

                (BUILTIN_ID,)

            ).fetchone()

            # Register the original dataset only once.

            if not exists:

                content = self.builtin_path.read_bytes()

                _, summary = validate_dataset_csv(content)

                self.insert(

                    connection,

                    BUILTIN_ID,

                    "ai4i2020.csv",

                    content,

                    summary,

                    True

                )

            # Select built-in dataset on first initialization.

            connection.execute("""

                INSERT OR IGNORE INTO dataset_state (
                    singleton,
                    active_dataset_id
                )

                VALUES (1, ?)

            """, (BUILTIN_ID,))


    # ==========================================
    # INSERT DATASET
    # ==========================================

    def insert(
        self,
        connection,
        dataset_id,
        filename,
        content,
        summary,
        builtin
    ):

        checksum = hashlib.sha256(
            content
        ).hexdigest()

        connection.execute("""

            INSERT INTO datasets (

                id,
                filename,
                checksum,
                content,
                summary,
                created_at,
                is_builtin

            )

            VALUES (?, ?, ?, ?, ?, ?, ?)

        """, (

            dataset_id,

            filename,

            checksum,

            content,

            json.dumps(
                summary,
                ensure_ascii=False
            ),

            datetime.now(
                timezone.utc
            ).isoformat(),

            int(builtin)

        ))


    # ==========================================
    # SERIALIZE DATASET INFORMATION
    # ==========================================

    @staticmethod
    def metadata(row):

        return {

            "id": row["id"],

            "filename": row["filename"],

            "checksum": row["checksum"],

            "size_bytes": row["size_bytes"],

            "created_at": row["created_at"],

            "is_builtin": bool(
                row["is_builtin"]
            ),

            "is_active": bool(
                row["is_active"]
            ),

            **json.loads(row["summary"])

        }


    # ==========================================
    # BASE DATASET QUERY
    # ==========================================

    @staticmethod
    def query(include_content=False):

        columns = """

            d.id,
            d.filename,
            d.checksum,
            d.summary,
            d.created_at,
            d.is_builtin,

            length(d.content) AS size_bytes,

            (d.id = s.active_dataset_id)
                AS is_active

        """

        if include_content:

            columns += ", d.content"

        return (

            "SELECT " + columns +

            " FROM datasets d"

            " CROSS JOIN dataset_state s"

            " WHERE s.singleton = 1"

        )


    # ==========================================
    # LIST REGISTERED DATASETS
    # ==========================================

    def list_datasets(self):

        with self.connect() as connection:

            rows = connection.execute(

                self.query() +

                " ORDER BY d.is_builtin DESC,"
                " d.created_at DESC"

            ).fetchall()

            return [

                self.metadata(row)

                for row in rows

            ]


    # ==========================================
    # GET INDIVIDUAL DATASET
    # ==========================================

    def get_dataset(self, dataset_id):

        with self.connect() as connection:

            row = connection.execute(

                self.query() + " AND d.id = ?",

                (dataset_id,)

            ).fetchone()

            if row is None:

                raise DatasetNotFoundError(
                    "Dataset not found."
                )

            return self.metadata(row)


    # ==========================================
    # GET ACTIVE DATASET
    # ==========================================

    def get_active_dataset(self):

        with self.connect() as connection:

            row = connection.execute(

                self.query() +

                " AND d.id = s.active_dataset_id"

            ).fetchone()

            if row is None:

                raise DatasetRegistryError(
                    "No active dataset is configured."
                )

            return self.metadata(row)


    # ==========================================
    # REGISTER UPLOADED DATASET
    # ==========================================

    def register_dataset(self, filename, content):

        if not isinstance(filename, str):

            raise DatasetRegistryError(
                "Invalid filename."
            )

        filename = filename.strip()

        if (

            not filename.lower().endswith(".csv")

            or len(filename) > 180

            or len(filename) <= 4

            or "/" in filename

            or "\\" in filename

            or any(

                ord(character) < 32

                or ord(character) == 127

                for character in filename

            )

        ):

            raise DatasetRegistryError(
                "Provide a valid CSV filename."
            )

        # Validate before inserting.

        _, summary = validate_dataset_csv(content)

        checksum = hashlib.sha256(
            content
        ).hexdigest()

        dataset_id = uuid.uuid4().hex

        with self.connect() as connection:

            connection.execute("BEGIN IMMEDIATE")

            duplicate = connection.execute(

                "SELECT 1 FROM datasets"
                " WHERE checksum = ?",

                (checksum,)

            ).fetchone()

            if duplicate:

                raise DatasetRegistryError(
                    "This exact CSV is already registered."
                )

            count = connection.execute(

                "SELECT COUNT(*) FROM datasets"
                " WHERE is_builtin = 0"

            ).fetchone()[0]

            if count >= MAX_UPLOADED_DATASETS:

                raise DatasetRegistryError(
                    "Dataset storage limit reached (20 uploads)."
                )

            self.insert(

                connection,

                dataset_id,

                filename,

                content,

                summary,

                False

            )

        return self.get_dataset(dataset_id)


    # ==========================================
    # ACTIVATE DATASET
    # ==========================================

    def activate_dataset(self, dataset_id):

        with self.connect() as connection:

            connection.execute("BEGIN IMMEDIATE")

            exists = connection.execute(

                "SELECT 1 FROM datasets WHERE id = ?",

                (dataset_id,)

            ).fetchone()

            if not exists:

                raise DatasetNotFoundError(
                    "Dataset not found."
                )

            connection.execute("""

                UPDATE dataset_state

                SET active_dataset_id = ?

                WHERE singleton = 1

            """, (dataset_id,))

            row = connection.execute(

                self.query() + " AND d.id = ?",

                (dataset_id,)

            ).fetchone()

            return self.metadata(row)


        # ==========================================
    # REMOVE DATASET
    # ==========================================

    def remove_dataset(self, dataset_id):

        with self.connect() as connection:

            connection.execute("BEGIN IMMEDIATE")

            row = connection.execute(
                self.query() + " AND d.id = ?",
                (dataset_id,)
            ).fetchone()

            # Check dataset existence

            if row is None:

                raise DatasetNotFoundError(
                    "Dataset not found."
                )

            # Protect built-in dataset

            if row["is_builtin"]:

                raise DatasetRegistryError(
                    "The built-in dataset cannot be removed."
                )

            # Protect active simulation dataset

            if row["is_active"]:

                raise DatasetRegistryError(
                    "Switch to another dataset "
                    "before removing this one."
                )

            # ======================================
            # PROTECT DEPLOYED AND ROLLBACK MODELS
            # ======================================

            deployment_exists = connection.execute("""
                SELECT 1
                FROM sqlite_master
                WHERE type = 'table'
                AND name = 'model_deployment'
            """).fetchone()

            if deployment_exists:

                protected_model = connection.execute("""
                    SELECT 1
                    FROM model_deployment

                    WHERE active_dataset_id = ?

                    OR (
                        has_previous = 1
                        AND previous_dataset_id = ?
                    )

                """, (
                    dataset_id,
                    dataset_id
                )).fetchone()

                if protected_model:

                    raise DatasetRegistryError(
                        "Dataset is protected by the "
                        "active or rollback model."
                    )

            # Remove unprotected dataset

            connection.execute("""
                DELETE FROM datasets
                WHERE id = ?
            """, (
                dataset_id,
            ))


    # ==========================================
    # LOAD ACTIVE DATASET FOR SIMULATOR
    # ==========================================

    def load_active_dataframe(self):

        with self.connect() as connection:

            row = connection.execute(

                self.query(include_content=True) +

                " AND d.id = s.active_dataset_id"

            ).fetchone()

            if row is None:

                raise DatasetRegistryError(
                    "No active dataset is configured."
                )

            content = bytes(row["content"])

            metadata = self.metadata(row)

        checksum = hashlib.sha256(
            content
        ).hexdigest()

        if checksum != metadata["checksum"]:

            raise DatasetRegistryError(
                "Stored dataset integrity check failed."
            )

        dataframe, _ = validate_dataset_csv(
            content
        )

        return dataframe, metadata

    def load_dataframe(self, dataset_id):
        """Load a specific registered dataset without activating it."""
        with self.connect() as connection:
            row = connection.execute(
                self.query(include_content=True) + " AND d.id = ?",
                (dataset_id,)
            ).fetchone()
            if row is None:
                raise DatasetNotFoundError("Dataset not found.")
            content = bytes(row["content"])
            metadata = self.metadata(row)

        if hashlib.sha256(content).hexdigest() != metadata["checksum"]:
            raise DatasetRegistryError("Stored dataset integrity check failed.")

        dataframe, _ = validate_dataset_csv(content)
        return dataframe, metadata
