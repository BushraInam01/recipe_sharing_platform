from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from recipes.models import Ingredient

from . import views


class NutritionSelectionErrorTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create_user(
            email="tester@example.com",
            password="Str0ng!pass99",
            full_name="Tester",
        )
        self.client.force_login(self.user)
        self.ingredient = Ingredient.objects.create(name="Onion")
        self.url = reverse("nutrition:calculator")

    @patch("nutrition.views.search_usda_foods", return_value=[])
    def test_missing_nonnumeric_and_zero_fdc_id_do_not_crash(self, _):
        for extra in ({}, {"fdc_id": "abc"}, {"fdc_id": "0"}, {"fdc_id": "-5"}):
            with self.subTest(extra=extra):
                response = self.client.post(
                    self.url, {"ingredient_id": self.ingredient.pk, **extra}
                )
                self.assertEqual(response.status_code, 302)
                self.assertIn(
                    f"ingredient={self.ingredient.pk}", response["Location"]
                )

    def test_invalid_ingredient_redirects_without_crash(self):
        response = self.client.post(
            self.url, {"ingredient_id": "999999", "fdc_id": "1"}
        )
        self.assertEqual(response.status_code, 302)


class NutritionRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = CustomUser.objects.create_user(
            email="limit@example.com",
            password="Str0ng!pass99",
            full_name="Limit",
        )
        self.client.force_login(self.user)
        self.ingredient = Ingredient.objects.create(name="Garlic")

    @patch("nutrition.views.search_usda_foods", return_value=[])
    def test_too_many_lookups_are_blocked(self, mock_search):
        url = reverse("nutrition:calculator")

        for _ in range(views.USDA_RATE_LIMIT + 5):
            self.client.get(url, {"ingredient": self.ingredient.pk})

        self.assertEqual(mock_search.call_count, views.USDA_RATE_LIMIT)

        response = self.client.get(url, {"ingredient": self.ingredient.pk})
        messages = [str(m) for m in response.context["messages"]]
        self.assertTrue(any("Too many" in m for m in messages))