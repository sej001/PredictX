from web import create_app
from web.extensions import db
from web.models import User


def revoke_user_sessions():

    app = create_app()

    with app.app_context():

        username = input(
            "Enter username: "
        ).strip().lower()

        user = db.session.execute(
            db.select(User).where(
                User.username == username
            )
        ).scalar_one_or_none()

        if user is None:

            print("User not found.")

            return

        print(f"User: {user.username}")
        print(f"Role: {user.role}")

        print(
            f"Current session version: "
            f"{user.session_version}"
        )

        confirmation = input(
            "Revoke all existing sessions? (yes/no): "
        ).strip().lower()

        if confirmation != "yes":

            print("Operation cancelled.")

            return

        try:

            user.invalidate_sessions()

            db.session.commit()

            print(
                "All existing sessions revoked successfully!"
            )

            print(
                f"New session version: "
                f"{user.session_version}"
            )

        except Exception:

            db.session.rollback()

            raise


if __name__ == "__main__":

    revoke_user_sessions()