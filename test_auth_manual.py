from getpass import getpass

from web import create_app
from web.services.auth_service import authenticate_user


app = create_app()


if __name__ == "__main__":

    with app.app_context():

        print("=" * 50)
        print("PredictX - Authentication Test")
        print("=" * 50)

        username = input("Username: ")
        password = getpass("Password: ")

        user = authenticate_user(
            username,
            password
        )

        if user is None:

            print("Authentication failed.")
            print("Invalid username or password.")

        else:

            print("Authentication successful!")
            print("User ID:", user.id)
            print("Username:", user.username)
            print("Role:", user.role)
            print("Account active:", user.is_active)
            print("Password change required:",
                  user.must_change_password)

        print("=" * 50)