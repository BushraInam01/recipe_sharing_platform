from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AuthenticationIntegrationTests(TestCase):
    def test_registration_page_loads(self):
        response = self.client.get(reverse("accounts:register"))

        self.assertEqual(response.status_code, 200)

    def test_user_can_register(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "email": "newuser@example.com",
                "full_name": "New User",
                "password1": "SecureTestPassword@927!",
                "password2": "SecureTestPassword@927!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            reverse("accounts:login"),
            fetch_redirect_response=False,
        )

        self.assertTrue(User.objects.filter(email="newuser@example.com").exists())

    def test_registration_normalizes_mixed_case_email(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "email": "Alice@Example.COM",
                "full_name": "Alice",
                "password1": "SecureTestPassword@927!",
                "password2": "SecureTestPassword@927!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(email="alice@example.com").exists())

    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "email": "invalid@example.com",
                "full_name": "Invalid User",
                "password1": "SecureTestPassword@927!",
                "password2": "DifferentPassword@927!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="invalid@example.com").exists())

    def test_login_page_loads(self):
        response = self.client.get(reverse("accounts:login"))

        self.assertEqual(response.status_code, 200)

    def test_user_can_login_with_email(self):
        User.objects.create_user(
            email="login@example.com",
            full_name="Login User",
            password="SecureTestPassword@927!",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "login@example.com",
                "password": "SecureTestPassword@927!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/")
        self.assertTrue(self.client.session.get("_auth_user_id"))

    def test_user_can_login_with_uppercase_email(self):
        User.objects.create_user(
            email="login@example.com",
            full_name="Login User",
            password="SecureTestPassword@927!",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "LOGIN@EXAMPLE.COM",
                "password": "SecureTestPassword@927!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.client.session.get("_auth_user_id"))

    def test_login_rejects_incorrect_password(self):
        User.objects.create_user(
            email="login@example.com",
            full_name="Login User",
            password="SecureTestPassword@927!",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "login@example.com",
                "password": "WrongPassword@927!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post_request(self):
        user = User.objects.create_user(
            email="logout@example.com",
            full_name="Logout User",
            password="SecureTestPassword@927!",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("accounts:logout"))

        self.assertEqual(response.status_code, 405)

    def test_user_can_logout_with_post_request(self):
        user = User.objects.create_user(
            email="logout@example.com",
            full_name="Logout User",
            password="SecureTestPassword@927!",
        )
        self.client.force_login(user)

        response = self.client.post(reverse("accounts:logout"))

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            reverse("accounts:login"),
            fetch_redirect_response=False,
        )
        self.assertNotIn("_auth_user_id", self.client.session)
