from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from nutrition.services import (
    _is_relevant_food,
    extract_nutrients,
    search_usda_foods,
)


class USDAIngredientMatchingTests(TestCase):

    def test_egg_matches_eggs(self):
        self.assertTrue(
            _is_relevant_food("egg", "Eggs, whole, raw")
        )

    def test_eggs_matches_egg(self):
        self.assertTrue(
            _is_relevant_food("eggs", "Egg, whole, raw")
        )

    def test_egg_does_not_match_eggplant(self):
        self.assertFalse(
            _is_relevant_food("egg", "Eggplant, raw")
        )

    def test_tomato_matches_tomatoes(self):
        self.assertTrue(
            _is_relevant_food("tomato", "Tomatoes, red, ripe, raw")
        )

    def test_tomatoes_matches_tomato(self):
        self.assertTrue(
            _is_relevant_food("tomatoes", "Tomato, red, raw")
        )

    @patch("nutrition.services._make_api_request")
    def test_search_returns_singular_and_plural_matches(
        self,
        mock_request,
    ):
        mock_request.return_value = {
            "foods": [
                {
                    "fdcId": 1001,
                    "description": "Eggs, whole, raw",
                    "dataType": "SR Legacy",
                },
                {
                    "fdcId": 1002,
                    "description": "Eggplant, raw",
                    "dataType": "SR Legacy",
                },
            ]
        }

        results = search_usda_foods("egg")

        self.assertEqual(
            [food["fdc_id"] for food in results],
            [1001],
        )


class CaloriesFallbackTests(TestCase):

    def test_calories_uses_2047_when_1008_is_missing(self):
        result = extract_nutrients({
            "foodNutrients": [
                {
                    "nutrient": {"id": 2047},
                    "amount": 165,
                },
            ],
        })

        self.assertEqual(
            result["calories_per_100g"],
            Decimal("165"),
        )

    def test_calories_uses_2048_when_1008_is_missing(self):
        result = extract_nutrients({
            "foodNutrients": [
                {
                    "nutrient": {"id": 2048},
                    "amount": 170,
                },
            ],
        })

        self.assertEqual(
            result["calories_per_100g"],
            Decimal("170"),
        )

    def test_calories_1008_takes_priority_over_fallback(self):
        result = extract_nutrients({
            "foodNutrients": [
                {
                    "nutrient": {"id": 2047},
                    "amount": 170,
                },
                {
                    "nutrient": {"id": 1008},
                    "amount": 165,
                },
            ],
        })

        self.assertEqual(
            result["calories_per_100g"],
            Decimal("165"),
        )
