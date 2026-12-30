
import unittest
import re

from web import create_app
from web.extensions import db
from web.models import User


class TestAdminRoutes(unittest.TestCase):

    # ==========================================
    # TEST ENVIRONMENT
    # ==========================================

    def setUp(self):

        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "RATELIMIT_ENABLED": False
        })

        self.client = self.app.test_client()

        with self.app.app_context():

            db.create_all()

            admin = User(
                full_name="Test Administrator",
                username="testadmin",
                email="admin@example.com",
                role="admin",
                account_active=True,
                must_change_password=False
            )

            admin.set_password("AdminTestPassword123!")

            worker = User(
                full_name="Test Worker",
                username="testworker",
                email="worker@example.com",
                role="worker",
                account_active=True,
                must_change_password=False
            )

            worker.set_password("WorkerTestPassword123!")

            db.session.add_all([admin, worker])
            db.session.commit()

            self.admin_id = admin.id
            self.worker_id = worker.id

        self.base_url = "/api/admin/users"

    def tearDown(self):

        with self.app.app_context():

            db.session.remove()
            db.drop_all()

    # ==========================================
    # HELPER FUNCTIONS
    # ==========================================

    def login(self, role="admin"):

        response = self.client.get("/login")

        html = response.get_data(as_text=True)

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            html
        )

        self.assertIsNotNone(match)

        token = match.group(1)

        if role == "admin":

            username = "testadmin"
            password = "AdminTestPassword123!"

        else:

            username = "testworker"
            password = "WorkerTestPassword123!"

        response = self.client.post(
            "/login",
            data={
                "username": username,
                "password": password,
                "csrf_token": token
            }
        )

        self.assertEqual(response.status_code, 302)

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)

        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            response.get_data(as_text=True)
        )

        self.assertIsNotNone(match)

        self.csrf_token = match.group(1)

    def headers(self):

        return {
            "X-CSRFToken": self.csrf_token
        }

    def new_user_data(self):

        return {
            "full_name": "New Test Worker",
            "username": "newworker",
            "email": "newworker@example.com",
            "role": "worker"
        }

    # ==========================================
    # AUTHORIZATION TESTS
    # ==========================================

    def test_unauthenticated_access(self):

        response = self.client.get(self.base_url)

        self.assertEqual(response.status_code, 401)

    def test_worker_cannot_list_users(self):

        self.login("worker")

        response = self.client.get(self.base_url)

        self.assertEqual(response.status_code, 403)

    def test_worker_cannot_create_user(self):

        self.login("worker")

        response = self.client.post(
            self.base_url,
            json=self.new_user_data(),
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 403)

    def test_worker_cannot_disable_user(self):

        self.login("worker")

        response = self.client.post(
            f"{self.base_url}/{self.admin_id}/disable",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 403)

    # ==========================================
    # USER RETRIEVAL TESTS
    # ==========================================

    def test_admin_can_list_users(self):

        self.login()

        response = self.client.get(self.base_url)

        self.assertEqual(response.status_code, 200)

        data = response.get_json()["data"]

        self.assertEqual(len(data["users"]), 2)

    def test_user_statistics(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}/statistics"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()["data"]

        self.assertEqual(data["total_users"], 2)
        self.assertEqual(data["administrators"], 1)
        self.assertEqual(data["workers"], 1)

    def test_get_individual_user(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}/{self.worker_id}"
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()["data"]

        self.assertEqual(data["username"], "testworker")

    def test_user_not_found(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}/99999"
        )

        self.assertEqual(response.status_code, 404)

    def test_sensitive_fields_are_hidden(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}/{self.worker_id}"
        )

        data = response.get_json()["data"]

        self.assertNotIn("password_hash", data)
        self.assertNotIn("session_version", data)
        self.assertNotIn("temporary_password", data)

    def test_search_users(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}?search=testworker"
        )

        data = response.get_json()["data"]

        self.assertEqual(len(data["users"]), 1)
        self.assertEqual(
            data["users"][0]["username"],
            "testworker"
        )

    def test_role_filter(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}?role=worker"
        )

        data = response.get_json()["data"]

        self.assertEqual(len(data["users"]), 1)

    def test_pagination(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}?page=1&per_page=1"
        )

        data = response.get_json()["data"]

        self.assertEqual(len(data["users"]), 1)
        self.assertTrue(data["pagination"]["has_next"])

    def test_invalid_pagination(self):

        self.login()

        response = self.client.get(
            f"{self.base_url}?page=abc"
        )

        self.assertEqual(response.status_code, 400)

    # ==========================================
    # ACCOUNT CREATION TESTS
    # ==========================================

    def test_create_user(self):

        self.login()

        response = self.client.post(
            self.base_url,
            json=self.new_user_data(),
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 201)

        data = response.get_json()["data"]

        self.assertIn("temporary_password", data)

        self.assertTrue(
            data["user"]["must_change_password"]
        )

        self.assertIsNotNone(
            data["user"]["temporary_password_expires_at"]
        )

        with self.app.app_context():

            user = db.session.get(
                User, data["user"]["id"]
            )

            self.assertTrue(
                user.check_password(
                    data["temporary_password"]
                )
            )

    def test_duplicate_username(self):

        self.login()

        payload = self.new_user_data()
        payload["username"] = "testworker"

        response = self.client.post(
            self.base_url,
            json=payload,
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 409)

    def test_invalid_email(self):

        self.login()

        payload = self.new_user_data()
        payload["email"] = "invalid-email"

        response = self.client.post(
            self.base_url,
            json=payload,
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_role(self):

        self.login()

        payload = self.new_user_data()
        payload["role"] = "superadmin"

        response = self.client.post(
            self.base_url,
            json=payload,
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 400)

    def test_unsupported_fields(self):

        self.login()

        payload = self.new_user_data()
        payload["account_active"] = False

        response = self.client.post(
            self.base_url,
            json=payload,
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 400)

    def test_missing_csrf_token(self):

        self.login()

        response = self.client.post(
            self.base_url,
            json=self.new_user_data()
        )

        self.assertEqual(response.status_code, 400)

    # ==========================================
    # ACCOUNT UPDATE TESTS
    # ==========================================

    def test_update_user(self):

        self.login()

        response = self.client.patch(
            f"{self.base_url}/{self.worker_id}",
            json={
                "full_name": "Updated Worker"
            },
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 200)

        with self.app.app_context():

            user = db.session.get(User, self.worker_id)

            self.assertEqual(
                user.full_name,
                "Updated Worker"
            )

    def test_cannot_change_own_role(self):

        self.login()

        response = self.client.patch(
            f"{self.base_url}/{self.admin_id}",
            json={"role": "worker"},
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 409)

    def test_empty_update(self):

        self.login()

        response = self.client.patch(
            f"{self.base_url}/{self.worker_id}",
            json={},
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 400)

    # ==========================================
    # ACCOUNT STATUS TESTS
    # ==========================================

    def test_disable_user(self):

        self.login()

        response = self.client.post(
            f"{self.base_url}/{self.worker_id}/disable",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 200)

        with self.app.app_context():

            user = db.session.get(User, self.worker_id)

            self.assertFalse(user.account_active)

    def test_enable_user(self):

        self.login()

        with self.app.app_context():

            user = db.session.get(User, self.worker_id)

            user.account_active = False
            db.session.commit()

        response = self.client.post(
            f"{self.base_url}/{self.worker_id}/enable",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 200)

        with self.app.app_context():

            user = db.session.get(User, self.worker_id)

            self.assertTrue(user.account_active)

    def test_cannot_disable_own_account(self):

        self.login()

        response = self.client.post(
            f"{self.base_url}/{self.admin_id}/disable",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # PASSWORD RESET TESTS
    # ==========================================

    def test_reset_password(self):

        self.login()

        response = self.client.post(
            f"{self.base_url}/{self.worker_id}/reset-password",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 200)

        data = response.get_json()["data"]

        self.assertIn("temporary_password", data)

        with self.app.app_context():

            user = db.session.get(User, self.worker_id)

            self.assertTrue(user.must_change_password)

            self.assertTrue(
                user.check_password(
                    data["temporary_password"]
                )
            )

            self.assertFalse(
                user.check_password(
                    "WorkerTestPassword123!"
                )
            )

    def test_cannot_reset_own_password(self):

        self.login()

        response = self.client.post(
            f"{self.base_url}/{self.admin_id}/reset-password",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # SESSION REVOCATION TESTS
    # ==========================================

    def test_revoke_user_sessions(self):

        self.login()

        with self.app.app_context():

            user = db.session.get(User, self.worker_id)

            old_version = user.session_version

        response = self.client.post(
            f"{self.base_url}/{self.worker_id}/revoke-sessions",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 200)

        with self.app.app_context():

            user = db.session.get(User, self.worker_id)

            self.assertEqual(
                user.session_version,
                old_version + 1
            )

    def test_cannot_revoke_own_sessions(self):

        self.login()

        response = self.client.post(
            f"{self.base_url}/{self.admin_id}/revoke-sessions",
            headers=self.headers()
        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # RESPONSE SECURITY TESTS
    # ==========================================

    def test_no_cache_header(self):

        self.login()

        response = self.client.get(self.base_url)

        self.assertIn(
            "no-store",
            response.headers["Cache-Control"]
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
