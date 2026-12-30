
from sqlalchemy import inspect, text

from web import create_app
from web.extensions import db


# ==========================================
# DATABASE MIGRATIONS
# ==========================================

USER_COLUMN_MIGRATIONS = {

    "session_version": (
        "ALTER TABLE users "
        "ADD COLUMN session_version "
        "INTEGER NOT NULL DEFAULT 1"
    ),

    "temporary_password_expires_at": (
        "ALTER TABLE users "
        "ADD COLUMN temporary_password_expires_at "
        "DATETIME"
    ),
}


# ==========================================
# UPGRADE USERS DATABASE
# ==========================================

def upgrade_users_database():

    app = create_app()

    with app.app_context():

        inspector = inspect(db.engine)

        if not inspector.has_table("users"):

            db.create_all()

            print("Users table created successfully.")

            return

        columns = {
            column["name"]
            for column in inspector.get_columns("users")
        }

        missing_columns = {

            name: statement

            for name, statement
            in USER_COLUMN_MIGRATIONS.items()

            if name not in columns
        }

        if not missing_columns:

            print("Database is already up to date.")

            return

        try:

            with db.engine.begin() as connection:

                for name, statement in missing_columns.items():

                    connection.execute(
                        text(statement)
                    )

            for name in missing_columns:

                print(
                    f"Column '{name}' added successfully."
                )

            print("Database upgrade completed.")
            print("Existing user accounts preserved.")

        except Exception:

            print("Database upgrade failed.")

            raise


if __name__ == "__main__":

    upgrade_users_database()
