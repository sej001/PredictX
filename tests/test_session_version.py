import sqlite3
from contextlib import closing
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]

DB_PATH = BASE_DIR / "database" / "users.db"


print("=" * 55)
print("PredictX - Session Version Verification")
print("=" * 55)

with closing(sqlite3.connect(DB_PATH)) as conn:

    users = conn.execute(
        """
        SELECT id, username, role, session_version
        FROM users
        """
    ).fetchall()

    for user in users:

        print(f"User ID: {user[0]}")
        print(f"Username: {user[1]}")
        print(f"Role: {user[2]}")
        print(f"Session Version: {user[3]}")
        print("-" * 55)

print("Database verification completed!")