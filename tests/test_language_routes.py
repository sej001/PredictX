"""Run in the real PredictX virtual environment, using isolated memory DB."""
import re
import unittest

from web import create_app
from web.extensions import db
from web.models import User

PASSWORD = "PredictX-Language-Test-2026!"
URL = "/dashboard/personal-settings"
LANGUAGE_URL = URL + "/language"


class TestLanguageRoutes(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "language-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "RATELIMIT_ENABLED": False,
        })
        self.assertEqual(
            self.app.config["SQLALCHEMY_DATABASE_URI"], "sqlite:///:memory:"
        )
        with self.app.app_context():
            db.create_all()
            for role in ("admin", "worker"):
                user = User(
                    full_name=role.title() + " Test",
                    username="language" + role,
                    email=role + "@example.com",
                    role=role,
                    account_active=True,
                    must_change_password=False,
                    theme="dark",
                    language="en",
                )
                user.set_password(PASSWORD)
                db.session.add(user)
            db.session.commit()
        self.client = self.app.test_client()
        self.addCleanup(self.cleanup_database)

    def cleanup_database(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def csrf(self, response):
        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            response.get_data(as_text=True),
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def login(self, role):
        token = self.csrf(self.client.get("/login"))
        response = self.client.post("/login", data={
            "username": "language" + role,
            "password": PASSWORD,
            "csrf_token": token,
        })
        self.assertEqual(response.status_code, 302)

    def stored_language(self, role):
        with self.app.app_context():
            return User.query.filter_by(username="language" + role).one().language

    def change_language(self, language):
        return self.client.post(LANGUAGE_URL, data={
            "language": language,
            "csrf_token": self.csrf(self.client.get(URL)),
        }, follow_redirects=True)

    def test_worker_can_choose_hindi(self):
        self.login("worker")
        response = self.change_language("hi")
        self.assertEqual(response.status_code, 200)
        self.assertIn('lang="hi"', response.get_data(as_text=True))
        self.assertIn("व्यक्तिगत सेटिंग्स", response.get_data(as_text=True))
        self.assertEqual(self.stored_language("worker"), "hi")
        self.assertEqual(self.stored_language("admin"), "en")

    def test_admin_japanese_persists_after_logout(self):
        self.login("admin")
        response = self.change_language("ja")
        self.assertIn("個人設定", response.get_data(as_text=True))
        self.client.post("/logout", data={"csrf_token": self.csrf(response)})
        self.login("admin")
        self.assertIn('lang="ja"', self.client.get(URL).get_data(as_text=True))
        self.assertEqual(self.stored_language("admin"), "ja")

    def test_invalid_language_rejected(self):
        self.login("worker")
        response = self.change_language("unsupported")
        self.assertIn("Unsupported language.", response.get_data(as_text=True))
        self.assertEqual(self.stored_language("worker"), "en")

    def test_missing_csrf_rejected(self):
        self.login("worker")
        response = self.client.post(LANGUAGE_URL, data={"language": "hi"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.stored_language("worker"), "en")

    def test_guest_cannot_update_preference(self):
        token = self.csrf(self.client.get("/login"))
        response = self.client.post(LANGUAGE_URL, data={
            "language": "ja", "csrf_token": token
        })
        self.assertIn(response.status_code, (302, 401, 403))
        self.assertEqual(self.stored_language("worker"), "en")
        self.assertEqual(self.stored_language("admin"), "en")


if __name__ == "__main__":
    unittest.main()
