from getpass import getpass

from web import create_app
from web.extensions import db
from web.models import User


app = create_app()


if __name__ == "__main__":

    with app.app_context():

        admin = db.session.get(User, 1)

        if admin is None or not admin.is_admin:
            print("Administrator not found.")
            raise SystemExit(1)

        print("=" * 50)
        print("PredictX - Administrator Password Reset")
        print("=" * 50)

        print("Current username:", admin.username)

        password = getpass("New password: ")
        confirm_password = getpass("Confirm new password: ")

        if password != confirm_password:
            print("Passwords do not match.")
            raise SystemExit(1)

        try:
            admin.set_password(password)

            # Correct the username typo
            admin.username = "admin"
            admin.must_change_password = False

            db.session.commit()

        except Exception:
            db.session.rollback()
            print("Password reset failed.")
            raise SystemExit(1)

        print("Password reset successfully!")
        print("Username:", admin.username)
        print("Role:", admin.role)
        print("=" * 50)