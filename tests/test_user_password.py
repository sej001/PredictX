import unittest

from web.models import User


class TestUserPassword(unittest.TestCase):

    def setUp(self):

        self.user = User(
            full_name="Test User",
            username="testuser",
            email="test@example.com",
            role="worker"
        )

        self.password = "PredictX-Test-2026!"

    def test_password_hashing(self):

        self.user.set_password(self.password)

        self.assertIsNotNone(
            self.user.password_hash
        )

        self.assertNotEqual(
            self.user.password_hash,
            self.password
        )

        self.assertTrue(
            self.user.password_hash.startswith("scrypt:")
        )

    def test_correct_password(self):

        self.user.set_password(self.password)

        self.assertTrue(
            self.user.check_password(self.password)
        )

    def test_incorrect_password(self):

        self.user.set_password(self.password)

        self.assertFalse(
            self.user.check_password("WrongPassword123!")
        )

    def test_short_password(self):

        with self.assertRaises(ValueError):

            self.user.set_password("short")

    def test_empty_password(self):

        with self.assertRaises(ValueError):

            self.user.set_password("")

    def test_invalid_password_type(self):

        with self.assertRaises(ValueError):

            self.user.set_password(123456789012)

    def test_long_password(self):

        with self.assertRaises(ValueError):

            self.user.set_password("a" * 129)

    def test_unique_password_hashes(self):

        self.user.set_password(self.password)

        first_hash = self.user.password_hash

        self.user.set_password(self.password)

        second_hash = self.user.password_hash

        self.assertNotEqual(
            first_hash,
            second_hash
        )

    def test_missing_password_hash(self):

        self.assertFalse(
            self.user.check_password(self.password)
        )

    def test_invalid_verification_input(self):

        self.user.set_password(self.password)

        self.assertFalse(
            self.user.check_password(None)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)