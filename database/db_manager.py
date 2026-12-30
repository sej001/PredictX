import sqlite3
from contextlib import closing
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "database" / "predictx.db"


def initialize_database():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(DB_PATH)) as conn, conn:

        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS machine_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                machine_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                source TEXT NOT NULL,
                product_type TEXT,
                air_temperature REAL,
                process_temperature REAL,
                rotational_speed INTEGER,
                torque REAL,
                tool_wear INTEGER,
                failure_probability REAL,
                failure_prediction INTEGER,
                anomaly_detected INTEGER,
                simulation_mode TEXT NOT NULL DEFAULT 'random',
                dataset_id TEXT,
                dataset_filename TEXT,
                model_version TEXT,
                model_dataset_id TEXT
            )
        """)

        conn.commit()

    print("PredictX database initialized successfully!")


def save_machine_reading(result):

    readings = result["readings"]

    with closing(sqlite3.connect(DB_PATH)) as conn, conn:

        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO machine_readings (
                machine_id,
                timestamp,
                source,
                product_type,
                air_temperature,
                process_temperature,
                rotational_speed,
                torque,
                tool_wear,
                failure_probability,
                failure_prediction,
                anomaly_detected,
                simulation_mode,
                dataset_id,
                dataset_filename,
                model_version,
                model_dataset_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            result["machine_id"],
            result["timestamp"],
            result["source"],
            readings["Type"],
            float(readings["Air temperature [K]"]),
            float(readings["Process temperature [K]"]),
            float(readings["Rotational speed [rpm]"]),
            float(readings["Torque [Nm]"]),
            float(readings["Tool wear [min]"]),
            result["failure_probability"],
            result["failure_prediction"],
            result["anomaly_detected"],
            result.get("simulation_mode", "random"),
            result.get("dataset_id"),
            result.get("dataset_filename"),
            result.get("model_version"),
            result.get("model_dataset_id")
        ))

        conn.commit()

    print("Machine reading saved successfully!")

def get_machine_history():

    with closing(sqlite3.connect(DB_PATH)) as conn, conn:

        query = """
            SELECT *
            FROM machine_readings
            ORDER BY timestamp ASC
        """

        df = pd.read_sql_query(query, conn)

    df["timestamp"] = pd.to_datetime(df["timestamp"], format="mixed", utc=True)

    return df
    
def get_filtered_history(
    machine_id=None,
    start_time=None,
    end_time=None,
    failures_only=False,
    anomalies_only=False
):

    query = """
        SELECT *
        FROM machine_readings
        WHERE 1=1
    """

    params = []

    if machine_id is not None:
        query += " AND machine_id = ?"
        params.append(machine_id)

    if start_time is not None:
        query += " AND julianday(timestamp) >= julianday(?)"
        params.append(start_time)

    if end_time is not None:
        query += " AND julianday(timestamp) <= julianday(?)"
        params.append(end_time)

    if failures_only:
        query += " AND failure_prediction = 1"

    if anomalies_only:
        query += " AND anomaly_detected = 1"

    query += " ORDER BY timestamp ASC"

    with closing(sqlite3.connect(DB_PATH)) as conn, conn:

        df = pd.read_sql_query(
            query,
            conn,
            params=params
        )

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        format="mixed",
        utc=True
    )

    return df

def upgrade_database():

    initialize_database()

    with closing(sqlite3.connect(DB_PATH)) as conn, conn:

        conn.execute("BEGIN IMMEDIATE")

        columns = {
            column[1]
            for column in conn.execute(
                "PRAGMA table_info(machine_readings)"
            )
        }

        migrations = {
            "model_version": "ALTER TABLE machine_readings ADD COLUMN model_version TEXT",
            "model_dataset_id": "ALTER TABLE machine_readings ADD COLUMN model_dataset_id TEXT",
            "simulation_mode":
                "ALTER TABLE machine_readings ADD COLUMN "
                "simulation_mode TEXT NOT NULL DEFAULT 'random'",

            "dataset_id":
                "ALTER TABLE machine_readings ADD COLUMN "
                "dataset_id TEXT",

            "dataset_filename":
                "ALTER TABLE machine_readings ADD COLUMN "
                "dataset_filename TEXT",
        }

        for column, sql in migrations.items():

            if column not in columns:
                conn.execute(sql)
                print(f"{column} column added successfully!")

    print("Database schema is up to date!")


if __name__ == "__main__":
    upgrade_database()