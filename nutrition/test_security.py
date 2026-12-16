from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from recipes.models import Ingredient

from . import views
from .models import NutritionRecord
from .test_helpers import add_ingredient_to_recipe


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
        add_ingredient_to_recipe(self.ingredient, self.user)
        self.url = reverse("nutrition:calculator")

    @patch("nutrition.views.search_usda_foods", return_value=[])
    def test_missing_nonnumeric_and_zero_fdc_id_do_not_crash(self, _):
        for extra in ({}, {"fdc_id": "abc"}, {"fdc_id": "0"}, {"fdc_id": "-5"}):
            with self.subTest(extra=extra):
                response = self.client.post(
                    self.url, {"ingredient_id": self.ingredient.pk, **extra}
                )
                self.assertEqual(response.status_code, 302)
                self.assertIn(f"ingredient={self.ingredient.pk}", response["Location"])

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
        add_ingredient_to_recipe(self.ingredient, self.user)

    @patch("nutrition.views.search_usda_foods", return_value=[])
    def test_too_many_lookups_are_blocked(self, mock_search):
        url = reverse("nutrition:calculator")

        for _ in range(views.USDA_RATE_LIMIT + 5):
            self.client.get(url, {"ingredient": self.ingredient.pk})

        self.assertEqual(mock_search.call_count, views.USDA_RATE_LIMIT)

        response = self.client.get(url, {"ingredient": self.ingredient.pk})
        messages = [str(m) for m in response.context["messages"]]
        self.assertTrue(any("Too many" in m for m in messages))


class NutritionSharedDataTests(TestCase):
    """Private ingredient names stay private; shared data is protected."""

    def setUp(self):
        cache.clear()
        self.owner = CustomUser.objects.create_user(
            email="owner@example.com",
            password="Str0ng!pass99",
            full_name="Owner",
        )
        self.other = CustomUser.objects.create_user(
            email="other@example.com",
            password="Str0ng!pass99",
            full_name="Other",
        )
        self.staff = CustomUser.objects.create_user(
            email="staff@example.com",
            password="Str0ng!pass99",
            full_name="Staff",
            is_staff=True,
        )
        self.rice = Ingredient.objects.create(name="Rice")
        add_ingredient_to_recipe(self.rice, self.owner)
        self.secret = Ingredient.objects.create(name="Grandma secret masala")
        add_ingredient_to_recipe(self.secret, self.owner, "private")
        self.url = reverse("nutrition:calculator")

    def food(self, fdc_id=1, description="Rice, white, raw"):
        return {
            "fdc_id": fdc_id,
            "description": description,
            "data_type": "Foundation",
        }

    def details(self, fdc_id, calories):
        return {
            "fdcId": fdc_id,
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": calories},
                {"nutrient": {"id": 1003}, "amount": 7},
                {"nutrient": {"id": 1005}, "amount": 80},
                {"nutrient": {"id": 1004}, "amount": 1},
            ],
        }

    def save_choice(self, user, fdc_id, calories):
        self.client.force_login(user)
        with (
            patch(
                "nutrition.views.search_usda_foods",
                return_value=[self.food(fdc_id)],
            ),
            patch(
                "nutrition.views.fetch_usda_food_details",
                return_value=self.details(fdc_id, calories),
            ),
        ):
            return self.client.post(
                self.url, {"ingredient_id": self.rice.pk, "fdc_id": fdc_id}
            )

    def test_private_ingredient_not_in_dropdown(self):
        self.client.force_login(self.other)
        response = self.client.get(self.url)

        self.assertContains(response, "Rice")
        self.assertNotContains(response, "Grandma secret masala")

    def test_private_ingredient_cannot_be_looked_up_by_id(self):
        self.client.force_login(self.other)
        response = self.client.get(self.url, {"ingredient": self.secret.pk})

        self.assertIsNone(response.context["selected_ingredient"])

        response = self.client.post(
            self.url, {"ingredient_id": self.secret.pk, "fdc_id": "1"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(NutritionRecord.objects.count(), 0)

    def test_owner_can_still_look_up_own_private_ingredient(self):
        self.client.force_login(self.owner)
        with patch("nutrition.views.search_usda_foods", return_value=[]):
            response = self.client.get(self.url, {"ingredient": self.secret.pk})

        self.assertEqual(response.context["selected_ingredient"], self.secret)

    def test_first_user_can_fill_empty_record(self):
        self.save_choice(self.owner, 1, 130)

        record = NutritionRecord.objects.get(ingredient=self.rice)
        self.assertEqual(record.calories_per_100g, 130)

    def test_other_user_cannot_overwrite_complete_record(self):
        self.save_choice(self.owner, 1, 130)

        response = self.save_choice(self.other, 2, 884)

        self.assertEqual(response.status_code, 302)
        record = NutritionRecord.objects.get(ingredient=self.rice)
        self.assertEqual(record.source_food_id, 1)
        self.assertEqual(record.calories_per_100g, 130)

    def test_staff_can_replace_complete_record(self):
        self.save_choice(self.owner, 1, 130)

        self.save_choice(self.staff, 2, 120)

        record = NutritionRecord.objects.get(ingredient=self.rice)
        self.assertEqual(record.source_food_id, 2)
        self.assertEqual(record.calories_per_100g, 120)

    def test_incomplete_record_can_be_completed_by_any_user(self):
        NutritionRecord.objects.create(
            ingredient=self.rice, source_food_id=9, calories_per_100g=None
        )

        self.save_choice(self.other, 3, 140)

        record = NutritionRecord.objects.get(ingredient=self.rice)
        self.assertEqual(record.source_food_id, 3)
        self.assertEqual(record.calories_per_100g, 140)

    def test_complete_record_does_not_call_usda_on_page_view_for_users(self):
        self.save_choice(self.owner, 1, 130)
        self.client.force_login(self.other)

        with patch("nutrition.views.search_usda_foods") as mock_search:
            self.client.get(self.url, {"ingredient": self.rice.pk})

        mock_search.assert_not_called()
