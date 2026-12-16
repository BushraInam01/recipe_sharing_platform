from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from recipes.models import Ingredient

from .models import NutritionRecord
from .test_helpers import add_ingredient_to_recipe


class NutritionCalculatorViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="nutrition@example.com",
            password="StrongPassword123!",
            full_name="Nutrition Tester",
        )

        self.ingredient = Ingredient.objects.create(name="Chicken")
        add_ingredient_to_recipe(self.ingredient, self.user)

        self.url = reverse("nutrition:calculator")
        self.ingredient_url = f"{self.url}?ingredient={self.ingredient.pk}"

    def create_complete_record(self):
        return NutritionRecord.objects.create(
            ingredient=self.ingredient,
            source_food_id=12345,
            calories_per_100g=Decimal(165),
            protein_per_100g=Decimal(31),
            carbohydrates_per_100g=Decimal(0),
            fat_per_100g=Decimal("3.6"),
        )

    def get_updated_food_data(self):
        return {
            "fdcId": 67890,
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": 200},
                {"nutrient": {"id": 1003}, "amount": 20},
                {"nutrient": {"id": 1005}, "amount": 10},
                {"nutrient": {"id": 1004}, "amount": 5},
            ],
        }

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_authenticated_user_can_open_calculator(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "nutrition/calculator.html",
        )

    def test_dropdown_only_contains_visible_recipe_ingredients(self):
        other_user = CustomUser.objects.create_user(
            email="other-nutrition@example.com",
            password="StrongPassword123!",
            full_name="Other User",
        )

        public_ingredient = Ingredient.objects.create(name="Public Tomato")
        add_ingredient_to_recipe(
            public_ingredient,
            other_user,
            visibility="public",
        )

        own_private_ingredient = Ingredient.objects.create(name="My Private Spice")
        add_ingredient_to_recipe(
            own_private_ingredient,
            self.user,
            visibility="private",
        )

        other_private_ingredient = Ingredient.objects.create(name="Secret Masala")
        add_ingredient_to_recipe(
            other_private_ingredient,
            other_user,
            visibility="private",
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        available_names = set(
            response.context["form"]
            .fields["ingredient"]
            .queryset.values_list("name", flat=True)
        )

        self.assertIn("Chicken", available_names)
        self.assertIn("Public Tomato", available_names)
        self.assertIn("My Private Spice", available_names)
        self.assertNotIn("Secret Masala", available_names)

        self.assertContains(response, "Public Tomato")
        self.assertContains(response, "My Private Spice")
        self.assertNotContains(response, "Secret Masala")

    @patch("nutrition.views.search_usda_foods")
    def test_get_searches_usda_for_selected_ingredient(
        self,
        mock_search,
    ):
        self.client.force_login(self.user)

        mock_search.return_value = [
            {
                "fdc_id": 12345,
                "description": "Chicken breast",
                "data_type": "Foundation",
            }
        ]

        response = self.client.get(
            self.url,
            {"ingredient": self.ingredient.pk},
        )

        self.assertEqual(response.status_code, 200)
        mock_search.assert_called_once_with("Chicken")
        self.assertEqual(
            response.context["food_results"][0]["fdc_id"],
            12345,
        )

    @patch("nutrition.views.search_usda_foods")
    def test_cached_nutrition_is_displayed_without_api_search(
        self,
        mock_search,
    ):
        self.client.force_login(self.user)

        record = self.create_complete_record()

        response = self.client.get(
            self.url,
            {"ingredient": self.ingredient.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["nutrition_record"],
            record,
        )
        mock_search.assert_not_called()

    def test_get_rejects_invalid_ingredient_id(self):
        self.client.force_login(self.user)

        response = self.client.get(
            self.url,
            {"ingredient": 999999},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].is_valid())

    def test_post_rejects_invalid_ingredient(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {
                "ingredient_id": 999999,
                "fdc_id": 12345,
            },
        )

        self.assertRedirects(response, self.url)
        self.assertEqual(NutritionRecord.objects.count(), 0)

    @patch("nutrition.views.fetch_usda_food_details")
    @patch("nutrition.views.search_usda_foods")
    def test_post_rejects_food_not_in_search_results(
        self,
        mock_search,
        mock_fetch,
    ):
        self.client.force_login(self.user)

        mock_search.return_value = [
            {
                "fdc_id": 12345,
                "description": "Chicken breast",
                "data_type": "Foundation",
            }
        ]

        response = self.client.post(
            self.url,
            {
                "ingredient_id": self.ingredient.pk,
                "fdc_id": 67890,
            },
        )

        self.assertRedirects(response, self.ingredient_url)
        mock_fetch.assert_not_called()
        self.assertEqual(NutritionRecord.objects.count(), 0)

    @patch("nutrition.views.fetch_usda_food_details")
    @patch("nutrition.views.search_usda_foods")
    def test_post_saves_valid_usda_nutrition_data(
        self,
        mock_search,
        mock_fetch,
    ):
        self.client.force_login(self.user)

        mock_search.return_value = [
            {
                "fdc_id": 12345,
                "description": "Chicken breast",
                "data_type": "Foundation",
            }
        ]

        mock_fetch.return_value = {
            "fdcId": 12345,
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": 165},
                {"nutrient": {"id": 1003}, "amount": 31},
                {"nutrient": {"id": 1005}, "amount": 0},
                {"nutrient": {"id": 1004}, "amount": 3.6},
            ],
        }

        response = self.client.post(
            self.url,
            {
                "ingredient_id": self.ingredient.pk,
                "fdc_id": 12345,
            },
        )

        self.assertRedirects(response, self.ingredient_url)

        record = NutritionRecord.objects.get(ingredient=self.ingredient)

        self.assertEqual(record.source_food_id, 12345)
        self.assertEqual(
            record.calories_per_100g,
            Decimal(165),
        )
        self.assertEqual(
            record.protein_per_100g,
            Decimal(31),
        )

        self.ingredient.refresh_from_db()

        self.assertEqual(
            self.ingredient.usda_fdc_id,
            12345,
        )

    @patch("nutrition.views.fetch_usda_food_details")
    @patch("nutrition.views.search_usda_foods")
    def test_ordinary_user_cannot_overwrite_complete_nutrition(
        self,
        mock_search,
        mock_fetch,
    ):
        self.client.force_login(self.user)
        original_record = self.create_complete_record()

        response = self.client.post(
            self.url,
            {
                "ingredient_id": self.ingredient.pk,
                "fdc_id": 67890,
            },
        )

        self.assertRedirects(response, self.ingredient_url)
        mock_search.assert_not_called()
        mock_fetch.assert_not_called()

        original_record.refresh_from_db()

        self.assertEqual(original_record.source_food_id, 12345)
        self.assertEqual(
            original_record.calories_per_100g,
            Decimal(165),
        )
        self.assertEqual(NutritionRecord.objects.count(), 1)

    @patch("nutrition.views.fetch_usda_food_details")
    @patch("nutrition.views.search_usda_foods")
    def test_staff_can_overwrite_complete_nutrition(
        self,
        mock_search,
        mock_fetch,
    ):
        self.client.force_login(self.user)

        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])

        original_record = self.create_complete_record()

        mock_search.return_value = [
            {
                "fdc_id": 67890,
                "description": "Chicken breast, cooked",
                "data_type": "Foundation",
            }
        ]

        mock_fetch.return_value = self.get_updated_food_data()

        response = self.client.post(
            self.url,
            {
                "ingredient_id": self.ingredient.pk,
                "fdc_id": 67890,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.ingredient_url)

        mock_search.assert_called_once_with("Chicken")
        mock_fetch.assert_called_once_with(67890)

        original_record.refresh_from_db()

        self.assertEqual(original_record.source_food_id, 67890)
        self.assertEqual(
            original_record.calories_per_100g,
            Decimal(200),
        )
        self.assertEqual(NutritionRecord.objects.count(), 1)

    @patch("nutrition.views.fetch_usda_food_details")
    @patch("nutrition.views.search_usda_foods")
    def test_post_rejects_mismatched_usda_response(
        self,
        mock_search,
        mock_fetch,
    ):
        self.client.force_login(self.user)

        mock_search.return_value = [
            {
                "fdc_id": 12345,
                "description": "Chicken breast",
                "data_type": "Foundation",
            }
        ]

        mock_fetch.return_value = {
            "fdcId": 67890,
            "foodNutrients": [],
        }

        response = self.client.post(
            self.url,
            {
                "ingredient_id": self.ingredient.pk,
                "fdc_id": 12345,
            },
        )

        self.assertRedirects(response, self.ingredient_url)
        self.assertEqual(NutritionRecord.objects.count(), 0)
