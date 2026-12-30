import unittest

from flask import Flask

from web.extensions import db
from web.models import User
from web.services.auth_service import authenticate_user


class TestAuthService(unittest.TestCase):

    def setUp(self):

        self.app = Flask(__name__)

        self.app.config.update(
            TESTING=True,
            SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
            SQLALCHEMY_TRACK_MODIFICATIONS=False
        )

        db.init_app(self.app)

        self.context = self.app.app_context()
        self.context.push()

        self.addCleanup(self.context.pop)
        self.addCleanup(db.engine.dispose)
        self.addCleanup(db.drop_all)
        self.addCleanup(db.session.remove)

        db.create_all()

        self.password = "PredictX-Test-2026!"

        self.admin = User(
            full_name="Test Administrator",
            username="testadmin",
            email="admin@example.com",
            role="admin",
            account_active=True,
            must_change_password=False
        )

        self.admin.set_password(self.password)

        self.worker = User(
            full_name="Test Worker",
            username="testworker",
            email="worker@example.com",
            role="worker",
            account_active=True,
            must_change_password=True
        )

        self.worker.set_password(self.password)

        db.session.add_all([
            self.admin,
            self.worker
        ])

        db.session.commit()

    def test_valid_admin_login(self):

        user = authenticate_user(
            "testadmin", self.password
        )

        self.assertIsNotNone(user)
        self.assertTrue(user.is_admin)

    def test_valid_worker_login(self):

        user = authenticate_user(
            "testworker", self.password
        )

        self.assertIsNotNone(user)
        self.assertTrue(user.is_worker)

    def test_incorrect_password(self):

        user = authenticate_user(
            "testadmin", "IncorrectPassword!"
        )

        self.assertIsNone(user)

    def test_unknown_username(self):

        user = authenticate_user(
            "unknownuser", self.password
        )

        self.assertIsNone(user)

    def test_disabled_account(self):

        self.worker.account_active = False
        db.session.commit()

        user = authenticate_user(
            "testworker", self.password
        )

        self.assertIsNone(user)

    def test_username_normalization(self):

        user = authenticate_user(
            "  TESTADMIN  ", self.password
        )

        self.assertIsNotNone(user)
        self.assertEqual(user.username, "testadmin")

    def test_empty_username(self):

        self.assertIsNone(
            authenticate_user("", self.password)
        )

    def test_empty_password(self):

        self.assertIsNone(
            authenticate_user("testadmin", "")
        )

    def test_invalid_username_type(self):

        self.assertIsNone(
            authenticate_user(None, self.password)
        )

    def test_invalid_password_type(self):

        self.assertIsNone(
            authenticate_user("testadmin", 123456)
        )

    def test_excessive_password_length(self):

        self.assertIsNone(
            authenticate_user("testadmin", "a" * 129)
        )

    def test_excessive_username_length(self):

        self.assertIsNone(
            authenticate_user("a" * 51, self.password)
        )

    def test_worker_password_change_required(self):

        user = authenticate_user(
            "testworker", self.password
        )

        self.assertIsNotNone(user)
        self.assertTrue(user.must_change_password)


if __name__ == "__main__":
    unittest.main(verbosity=2)