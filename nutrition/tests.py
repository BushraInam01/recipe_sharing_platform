from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings

from recipes.models import Ingredient

from .models import NutritionRecord
from .services import (
    USDAAPIError,
    cache_nutrition_record,
    extract_nutrients,
    fetch_usda_food_details,
    search_usda_foods,
)


class USDAFoodSearchTests(TestCase):
    @patch("nutrition.services._make_api_request")
    def test_search_returns_food_results(self, mock_request):
        mock_request.return_value = {
            "foods": [
                {
                    "fdcId": 12345,
                    "description": "Chicken breast",
                    "dataType": "Foundation",
                }
            ]
        }

        results = search_usda_foods("chicken")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["fdc_id"], 12345)
        self.assertEqual(results[0]["description"], "Chicken breast")

    @patch("nutrition.services._make_api_request")
    def test_search_returns_empty_list_when_no_foods_found(
        self,
        mock_request,
    ):
        mock_request.return_value = {"foods": []}

        self.assertEqual(search_usda_foods("unknown food"), [])

    def test_search_rejects_empty_query(self):
        with self.assertRaises(ValueError):
            search_usda_foods("   ")

    @patch("nutrition.services._make_api_request")
    def test_search_uses_usda_search_endpoint(self, mock_request):
        mock_request.return_value = {"foods": []}

        search_usda_foods("chicken")

        mock_request.assert_called_once()
        self.assertEqual(
            mock_request.call_args.args[0],
            "foods/search",
        )

    @patch("nutrition.services._make_api_request")
    def test_water_search_keeps_plain_drinking_water(
        self,
        mock_request,
    ):
        mock_request.return_value = {
            "foods": [
                {
                    "fdcId": 174158,
                    "description": "Water, bottled, generic",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 173647,
                    "description": "Beverages, water, tap, drinking",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 175103,
                    "description": "Beverages, water, tap, municipal",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 169301,
                    "description": "Water convolvulus, raw",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171856,
                    "description": "Crackers, water biscuits",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171869,
                    "description": "Beverages, carbonated, tonic water",
                    "dataType": "SR Legacy",
                },
            ]
        }

        results = search_usda_foods("Water")

        self.assertEqual(
            [food["fdc_id"] for food in results],
            [174158, 173647, 175103],
        )

    @patch("nutrition.services._make_api_request")
    def test_chicken_search_excludes_unrelated_foods(
        self,
        mock_request,
    ):
        mock_request.return_value = {
            "foods": [
                {
                    "fdcId": 173858,
                    "description": "Chicken spread",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 169886,
                    "description": "Chicken, meatless",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 173564,
                    "description": "Fat, chicken",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171624,
                    "description": "Frankfurter, chicken",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171119,
                    "description": "Chicken, feet, boiled",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171116,
                    "description": "Chicken, ground, raw",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171110,
                    "description": "Chicken, canned, no broth",
                    "dataType": "SR Legacy",
                },
            ]
        }

        results = search_usda_foods("Chicken")

        self.assertEqual(
            [food["fdc_id"] for food in results],
            [171119, 171116],
        )

    @patch("nutrition.services._make_api_request")
    def test_cooking_oil_search_keeps_genuine_cooking_oils(
        self,
        mock_request,
    ):
        mock_request.return_value = {
            "foods": [
                {
                    "fdcId": 171024,
                    "description": "Oil, cottonseed, salad or cooking",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171413,
                    "description": "Oil, olive, salad or cooking",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171410,
                    "description": "Oil, peanut, salad or cooking",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 171430,
                    "description": "Oil, PAM cooking spray, original",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 12345,
                    "description": "Oil, fish",
                    "dataType": "SR Legacy",
                },
            ]
        }

        results = search_usda_foods("Cooking Oil")

        self.assertEqual(
            [food["fdc_id"] for food in results],
            [171024, 171413, 171410, 171430],
        )

    @patch("nutrition.services._make_api_request")
    def test_search_ignores_results_without_id_or_description(
        self,
        mock_request,
    ):
        mock_request.return_value = {
            "foods": [
                {
                    "fdcId": 12345,
                    "description": "Chicken breast",
                },
                {
                    "description": "Chicken breast",
                },
                {
                    "fdcId": 12346,
                    "description": "",
                },
            ]
        }

        results = search_usda_foods("chicken")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["fdc_id"], 12345)


class USDAFoodDetailsTests(TestCase):
    @patch("nutrition.services._make_api_request")
    def test_fetches_food_details(self, mock_request):
        mock_request.return_value = {
            "fdcId": 12345,
            "description": "Chicken breast",
        }

        result = fetch_usda_food_details(12345)

        self.assertEqual(result["fdcId"], 12345)
        mock_request.assert_called_once_with("food/12345")

    def test_rejects_invalid_food_id(self):
        for invalid_id in (0, -1, "12345", True):
            with self.subTest(fdc_id=invalid_id):
                with self.assertRaises(ValueError):
                    fetch_usda_food_details(invalid_id)


class NutrientExtractionTests(TestCase):
    def test_extracts_supported_nutrients(self):
        food_data = {
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": 165},
                {"nutrient": {"id": 1003}, "amount": 31.02},
                {"nutrient": {"id": 1005}, "amount": 0},
                {"nutrient": {"id": 1004}, "amount": 3.57},
            ]
        }

        result = extract_nutrients(food_data)

        self.assertEqual(
            result["calories_per_100g"],
            Decimal(165),
        )
        self.assertEqual(
            result["protein_per_100g"],
            Decimal("31.02"),
        )
        self.assertEqual(
            result["carbohydrates_per_100g"],
            Decimal(0),
        )
        self.assertEqual(
            result["fat_per_100g"],
            Decimal("3.57"),
        )

    def test_missing_nutrients_remain_none(self):
        result = extract_nutrients({"foodNutrients": []})

        self.assertIsNone(result["calories_per_100g"])
        self.assertIsNone(result["protein_per_100g"])
        self.assertIsNone(result["carbohydrates_per_100g"])
        self.assertIsNone(result["fat_per_100g"])

    def test_invalid_and_negative_nutrients_are_ignored(self):
        food_data = {
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": -10},
                {"nutrient": {"id": 1003}, "amount": "invalid"},
            ]
        }

        result = extract_nutrients(food_data)

        self.assertIsNone(result["calories_per_100g"])
        self.assertIsNone(result["protein_per_100g"])


class NutritionCacheTests(TestCase):
    def setUp(self):
        self.ingredient = Ingredient.objects.create(name="Chicken")

        self.food_data = {
            "fdcId": 12345,
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": 165},
                {"nutrient": {"id": 1003}, "amount": 31},
                {"nutrient": {"id": 1005}, "amount": 0},
                {"nutrient": {"id": 1004}, "amount": 3.6},
            ],
        }

    def test_saves_nutrition_record(self):
        record = cache_nutrition_record(
            self.ingredient,
            self.food_data,
        )

        self.assertEqual(NutritionRecord.objects.count(), 1)
        self.assertEqual(record.source_food_id, 12345)
        self.assertEqual(
            record.calories_per_100g,
            Decimal(165),
        )

        self.ingredient.refresh_from_db()
        self.assertEqual(self.ingredient.usda_fdc_id, 12345)

    def test_complete_existing_record_cannot_be_overwritten_by_default(
        self,
    ):
        first_record = cache_nutrition_record(
            self.ingredient,
            self.food_data,
        )

        updated_data = {
            "fdcId": 67890,
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": 200},
                {"nutrient": {"id": 1003}, "amount": 20},
                {"nutrient": {"id": 1005}, "amount": 10},
                {"nutrient": {"id": 1004}, "amount": 5},
            ],
        }

        with self.assertRaises(PermissionError):
            cache_nutrition_record(
                self.ingredient,
                updated_data,
            )

        first_record.refresh_from_db()

        self.assertEqual(first_record.source_food_id, 12345)
        self.assertEqual(
            first_record.calories_per_100g,
            Decimal(165),
        )

    def test_staff_can_explicitly_overwrite_complete_record(self):
        first_record = cache_nutrition_record(
            self.ingredient,
            self.food_data,
        )

        updated_data = {
            "fdcId": 67890,
            "foodNutrients": [
                {"nutrient": {"id": 1008}, "amount": 200},
                {"nutrient": {"id": 1003}, "amount": 20},
                {"nutrient": {"id": 1005}, "amount": 10},
                {"nutrient": {"id": 1004}, "amount": 5},
            ],
        }

        second_record = cache_nutrition_record(
            self.ingredient,
            updated_data,
            allow_overwrite=True,
        )

        self.assertEqual(first_record.pk, second_record.pk)
        self.assertEqual(second_record.source_food_id, 67890)
        self.assertEqual(
            second_record.calories_per_100g,
            Decimal(200),
        )
        self.assertEqual(NutritionRecord.objects.count(), 1)

    def test_incomplete_existing_record_can_be_updated(self):
        cache_nutrition_record(
            self.ingredient,
            {
                "fdcId": 12345,
                "foodNutrients": [],
            },
        )

        updated_record = cache_nutrition_record(
            self.ingredient,
            self.food_data,
        )

        self.assertEqual(NutritionRecord.objects.count(), 1)
        self.assertEqual(updated_record.source_food_id, 12345)
        self.assertEqual(
            updated_record.calories_per_100g,
            Decimal(165),
        )

    def test_missing_nutrients_are_cached_as_none(self):
        record = cache_nutrition_record(
            self.ingredient,
            {
                "fdcId": 12345,
                "foodNutrients": [],
            },
        )

        self.assertIsNone(record.calories_per_100g)
        self.assertIsNone(record.protein_per_100g)

    def test_invalid_food_id_is_rejected(self):
        with self.assertRaises(ValueError):
            cache_nutrition_record(
                self.ingredient,
                {
                    "fdcId": 0,
                    "foodNutrients": [],
                },
            )

        self.assertEqual(NutritionRecord.objects.count(), 0)


class USDAConfigurationTests(TestCase):
    @override_settings(USDA_API_KEY="")
    def test_missing_api_key_raises_clear_error(self):
        from nutrition.services import _make_api_request

        with self.assertRaisesMessage(
            USDAAPIError,
            "USDA API key is not configured.",
        ):
            _make_api_request("foods/search", {"query": "chicken"})

    @patch("nutrition.services.urlopen")
    @override_settings(USDA_API_KEY="test-api-key")
    def test_api_timeout_raises_clear_error(self, mock_urlopen):
        from urllib.error import URLError

        from nutrition.services import _make_api_request

        mock_urlopen.side_effect = URLError("Connection timed out")

        with self.assertRaisesMessage(
            USDAAPIError,
            "Unable to connect to USDA API. Please try again.",
        ):
            _make_api_request("foods/search", {"query": "chicken"})
