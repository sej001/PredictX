import re
from getpass import getpass

from sqlalchemy.exc import IntegrityError

from web import create_app
from web.extensions import db
from web.models import User


def create_admin():

    app = create_app()

    with app.app_context():

        print("=" * 50)
        print("PredictX - Administrator Setup")
        print("=" * 50)

        existing_admin = User.query.filter_by(
            role="admin"
        ).first()

        if existing_admin is not None:

            print("An administrator account already exists.")
            print("Setup cancelled.")
            return

        # Collect administrator information
        full_name = input("Full name: ").strip()
        username = input("Username: ").strip().lower()
        email = input("Email: ").strip().lower()

        # Validate full name
        if not 1 <= len(full_name) <= 100:

            print("Invalid full name.")
            return

        # Validate username
        if not re.fullmatch(
            r"[a-z0-9_.-]{3,50}", username
        ):

            print(
                "Username must contain 3-50 valid characters."
            )
            return

        # Basic email validation
        if len(email) > 254 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):

            print("Invalid email address.")
            return

        # Check duplicate username
        if User.query.filter_by(
            username=username
        ).first():

            print("Username already exists.")
            return

        # Check duplicate email
        if User.query.filter_by(
            email=email
        ).first():

            print("Email already exists.")
            return

        # Secure password input
        password = getpass("Password: ")
        confirm_password = getpass("Confirm password: ")

        if password != confirm_password:

            print("Passwords do not match.")
            return

        # Create administrator
        admin = User(
            full_name=full_name,
            username=username,
            email=email,
            role="admin",
            account_active=True,
            must_change_password=False,
            theme="dark",
            language="en"
        )

        try:

            admin.set_password(password)

        except ValueError as error:

            print(error)
            return

        try:

            db.session.add(admin)
            db.session.commit()

        except IntegrityError:

            db.session.rollback()
            print("Account creation failed.")
            return

        print("=" * 50)
        print("Administrator created successfully!")
        print("Username:", admin.username)
        print("Role:", admin.role)
        print("Account active:", admin.account_active)
        print("=" * 50)


if __name__ == "__main__":
    create_admin()