from web import create_app
from web.extensions import db
from web.models import User


app = create_app()


if __name__ == "__main__":

    with app.app_context():

        db.create_all()

        print("=" * 50)
        print("PredictX User Database")
        print("=" * 50)

        print("User database initialized successfully!")

        print(
            "Total user accounts:",
            User.query.count()
        )

        print("=" * 50)