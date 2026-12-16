from django.contrib import admin
from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import CustomUserAdmin
from .forms import CustomUserChangeForm, CustomUserCreationForm
from .models import CustomUser


class CustomUserModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="user@example.com",
            full_name="Test User",
            password="StrongPassword@123",
        )

    def test_user_is_created_with_normalized_email(self):
        self.assertEqual(self.user.email, "user@example.com")

    def test_password_is_hashed(self):
        self.assertNotEqual(self.user.password, "StrongPassword@123")
        self.assertTrue(self.user.check_password("StrongPassword@123"))

    def test_user_authenticates_with_email(self):
        authenticated_user = authenticate(
            email="user@example.com",
            password="StrongPassword@123",
        )
        self.assertEqual(authenticated_user, self.user)

    def test_user_rejects_incorrect_password(self):
        authenticated_user = authenticate(
            email="user@example.com",
            password="WrongPassword@123",
        )
        self.assertIsNone(authenticated_user)

    def test_duplicate_email_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CustomUser.objects.create_user(
                email="user@example.com",
                full_name="Another User",
                password="AnotherPassword@123",
            )

    def test_superuser_permissions(self):
        admin_user = CustomUser.objects.create_superuser(
            email="admin@example.com",
            full_name="Admin User",
            password="StrongAdminPassword@123",
        )
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.is_active)

    def test_user_email_is_fully_lowercased(self):
        user = CustomUser.objects.create_user(
            email="Alice@Example.COM",
            full_name="Alice",
            password="StrongPassword@123",
        )

        self.assertEqual(user.email, "alice@example.com")

    def test_duplicate_email_with_different_case_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CustomUser.objects.create_user(
                email="USER@EXAMPLE.COM",
                full_name="Another User",
                password="AnotherPassword@123",
            )


class CustomUserAdminTests(TestCase):
    def test_custom_user_is_registered_in_admin(self):
        self.assertIsInstance(
            admin.site._registry[CustomUser],
            CustomUserAdmin,
        )

    def test_admin_creation_form_creates_user(self):
        form = CustomUserCreationForm(
            data={
                "email": "newuser@example.com",
                "full_name": "New User",
                "password1": "StrongPassword@123",
                "password2": "StrongPassword@123",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)

        user = form.save()

        self.assertEqual(user.email, "newuser@example.com")
        self.assertTrue(user.check_password("StrongPassword@123"))

    def test_admin_change_form_uses_custom_user_model(self):
        self.assertIs(CustomUserChangeForm._meta.model, CustomUser)


class CustomUserAdminIntegrationTests(TestCase):
    def setUp(self):
        self.admin_user = CustomUser.objects.create_superuser(
            email="admin@example.com",
            full_name="Admin User",
            password="StrongAdminPassword@123",
        )
        self.client.force_login(self.admin_user)

    def test_admin_add_user_page_loads(self):
        response = self.client.get(reverse("admin:accounts_customuser_add"))

        self.assertEqual(response.status_code, 200)

    def test_admin_can_create_user(self):
        response = self.client.post(
            reverse("admin:accounts_customuser_add"),
            {
                "email": "created@example.com",
                "full_name": "Created User",
                "password1": "StrongPassword@123",
                "password2": "StrongPassword@123",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)

        created_user = CustomUser.objects.get(email="created@example.com")

        self.assertTrue(created_user.check_password("StrongPassword@123"))
