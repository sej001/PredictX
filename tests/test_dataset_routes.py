
import io
import re
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from web import create_app
from web.extensions import db
from web.models import User

from src.datasets.dataset_registry import BUILTIN_ID


HEADER = (
    b"Type,Air temperature [K],Process temperature [K],"
    b"Rotational speed [rpm],Torque [Nm],Tool wear [min]\n"
)

BUILTIN_CSV = HEADER + b"L,298.9,310.2,2737,8.8,142\n"
UPLOAD_CSV = HEADER + b"M,303.5,312.9,1883,23.3,100\n"


class TestDatasetRoutes(unittest.TestCase):

    def setUp(self):

        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        folder = Path(temporary.name)

        builtin = folder / "ai4i2020.csv"
        builtin.write_bytes(BUILTIN_CSV)

        self.app = create_app({

            "TESTING": True,
            "SECRET_KEY": "dataset-test-only",

            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",

            "WTF_CSRF_ENABLED": True,
            "RATELIMIT_ENABLED": False,

            "DATASET_DB_PATH": folder / "datasets.db",
            "DATASET_BUILTIN_PATH": builtin,

        })

        self.addCleanup(self.cleanup_database)

        with self.app.app_context():

            db.create_all()

            for role in ("admin", "worker"):

                account = User(
                    full_name=f"Dataset Test {role.title()}",
                    username=f"dataset{role}",
                    email=f"{role}@example.test",
                    role=role,
                    account_active=True,
                    must_change_password=False,
                )

                account.set_password(
                    "DatasetTestPassword123!"
                )

                db.session.add(account)

            db.session.commit()

        self.client = self.app.test_client()
        self.url = "/api/admin/datasets"

    def cleanup_database(self):

        with self.app.app_context():

            db.session.remove()

            try:
                db.drop_all()

            finally:
                db.engine.dispose()

    def token(self, response):

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            response.get_data(as_text=True)
        )

        self.assertIsNotNone(match)

        return match.group(1)

    def login(self, role="admin"):

        response = self.client.post(
            "/login",
            data={
                "username": f"dataset{role}",
                "password": "DatasetTestPassword123!",
                "csrf_token": self.token(
                    self.client.get("/login")
                ),
            }
        )

        self.assertEqual(response.status_code, 302)

        self.headers = {
            "X-CSRFToken": self.token(
                self.client.get("/dashboard")
            )
        }

    def upload(
        self,
        content=UPLOAD_CSV,
        filename="new.csv",
        headers=None
    ):

        return self.client.post(
            self.url,

            data={
                "file": (
                    io.BytesIO(content),
                    filename
                )
            },

            headers=(
                self.headers
                if headers is None
                else headers
            ),
        )

    def active(self):

        response = self.client.get(
            self.url + "/active"
        )

        self.assertEqual(response.status_code, 200)

        return response.get_json()["data"]

    # ==========================================
    # AUTHORIZATION TESTS
    # ==========================================

    def test_guest_denied(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 401)

    def test_worker_denied(self):

        self.login("worker")

        self.assertEqual(
            self.client.get(self.url).status_code,
            403
        )

        self.assertEqual(
            self.upload().status_code,
            403
        )

        self.assertEqual(
            self.client.post(
                self.url + f"/{BUILTIN_ID}/activate",
                headers=self.headers
            ).status_code,
            403
        )

        self.assertEqual(
            self.client.delete(
                self.url + f"/{BUILTIN_ID}",
                headers=self.headers
            ).status_code,
            403
        )

    def test_admin_can_list(self):

        self.login()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.get_json()["data"]

        self.assertEqual(len(data["datasets"]), 1)

        self.assertEqual(
            data["active_dataset_id"],
            BUILTIN_ID
        )

        self.assertNotIn(
            "content",
            data["datasets"][0]
        )

        self.assertIn(
            "no-store",
            response.headers["Cache-Control"]
        )

    # ==========================================
    # DATASET UPLOAD TESTS
    # ==========================================

    def test_upload_does_not_activate(self):

        self.login()

        response = self.upload()

        self.assertEqual(response.status_code, 201)

        data = response.get_json()["data"]

        self.assertFalse(data["is_active"])
        self.assertEqual(data["row_count"], 1)

        self.assertEqual(
            self.active()["id"],
            BUILTIN_ID
        )

    def test_duplicate_upload_rejected(self):

        self.login()

        self.assertEqual(
            self.upload().status_code,
            201
        )

        self.assertEqual(
            self.upload(filename="copy.csv").status_code,
            400
        )

    def test_invalid_csv_rejected(self):

        self.login()

        self.assertEqual(
            self.upload(content=b"invalid").status_code,
            400
        )

        self.assertEqual(
            self.active()["id"],
            BUILTIN_ID
        )

    def test_invalid_extension_rejected(self):

        self.login()

        self.assertEqual(
            self.upload(filename="new.txt").status_code,
            400
        )

    def test_missing_csrf_rejected(self):

        self.login()

        self.assertEqual(
            self.upload(headers={}).status_code,
            400
        )

    def test_file_size_limit(self):

        self.login()

        with patch(
            "web.routes.datasets.MAX_CSV_BYTES",
            8
        ):

            self.assertEqual(
                self.upload().status_code,
                413
            )

    # ==========================================
    # DATASET ACTIVATION AND DELETION
    # ==========================================

    def test_activate_and_remove(self):

        self.login()

        dataset_id = (
            self.upload().get_json()["data"]["id"]
        )

        url = self.url + "/" + dataset_id

        self.assertEqual(
            self.client.post(
                url + "/activate",
                headers=self.headers
            ).status_code,
            200
        )

        self.assertEqual(
            self.active()["id"],
            dataset_id
        )

        # Active datasets cannot be deleted.

        self.assertEqual(
            self.client.delete(
                url,
                headers=self.headers
            ).status_code,
            400
        )

        # Restore the original dataset.

        self.assertEqual(
            self.client.post(
                self.url + f"/{BUILTIN_ID}/activate",
                headers=self.headers
            ).status_code,
            200
        )

        # Delete the inactive uploaded dataset.

        self.assertEqual(
            self.client.delete(
                url,
                headers=self.headers
            ).status_code,
            200
        )

        self.assertEqual(
            self.client.get(url).status_code,
            404
        )

    def test_builtin_cannot_be_removed(self):

        self.login()

        self.assertEqual(
            self.client.delete(
                self.url + f"/{BUILTIN_ID}",
                headers=self.headers
            ).status_code,
            400
        )

    def test_unknown_dataset_not_found(self):

        self.login()

        self.assertEqual(
            self.client.post(
                self.url + "/missing/activate",
                headers=self.headers
            ).status_code,
            404
        )

        self.assertEqual(
            self.active()["id"],
            BUILTIN_ID
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)