from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from accounts.models import CustomUser
from planner.models import MealPlanEntry, WeeklyMealPlan
from planner.services import build_shopping_list
from recipes.models import Ingredient, Recipe, RecipeIngredient


class ShoppingListTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="shopping@example.com",
            full_name="Shopping User",
            password="StrongPassword@123",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other-shopping@example.com",
            full_name="Other Shopping User",
            password="StrongPassword@123",
        )

        self.plan = WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=date(2026, 12, 7),
        )

        self.chicken = Ingredient.objects.create(name="Chicken")
        self.onion = Ingredient.objects.create(name="Onion")
        self.oil = Ingredient.objects.create(name="Cooking Oil")

        self.recipe = Recipe.objects.create(
            author=self.user,
            title="Chicken Curry",
            description="Chicken curry recipe.",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=15,
            cooking_time=30,
            servings=4,
        )

    def add_ingredient(self, ingredient, quantity, unit, notes=""):
        return RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=ingredient,
            quantity=Decimal(quantity),
            unit=unit,
            notes=notes,
        )

    def add_meal(self, servings, meal_date=date(2026, 12, 7)):
        return MealPlanEntry.objects.create(
            meal_plan=self.plan,
            recipe=self.recipe,
            meal_date=meal_date,
            meal_type=MealPlanEntry.MealType.LUNCH,
            servings=servings,
        )

    def test_shopping_list_scales_quantities_by_planned_servings(self):
        self.add_ingredient(self.chicken, "500", "g")
        self.add_meal(servings=2)

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["ingredient"], "Chicken")
        self.assertEqual(items[0]["quantity"], Decimal("250.000"))
        self.assertEqual(items[0]["unit"], "g")

    def test_shopping_list_combines_same_ingredient_and_unit(self):
        self.add_ingredient(self.chicken, "500", "g")
        self.add_meal(servings=4)
        self.add_meal(servings=2, meal_date=date(2026, 12, 8))

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["quantity"], Decimal("750.000"))

    def test_shopping_list_converts_mass_units_to_grams(self):
        self.add_ingredient(self.chicken, "1", "kg")
        self.add_ingredient(self.chicken, "500", "g")
        self.add_ingredient(self.chicken, "250000", "mg")
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["quantity"], Decimal("1750.000"))
        self.assertEqual(items[0]["unit"], "g")

    def test_shopping_list_converts_volume_units_to_milliliters(self):
        self.add_ingredient(self.oil, "1", "l")
        self.add_ingredient(self.oil, "2", "tbsp")
        self.add_ingredient(self.oil, "1", "tsp")
        self.add_ingredient(self.oil, "1", "cup")
        self.add_ingredient(self.oil, "10", "ml")
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["quantity"], Decimal("1285.000"))
        self.assertEqual(items[0]["unit"], "ml")

    def test_shopping_list_does_not_mix_mass_and_volume(self):
        self.add_ingredient(self.oil, "100", "g")
        self.add_ingredient(self.oil, "100", "ml")
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 2)
        self.assertEqual({item["unit"] for item in items}, {"g", "ml"})

    def test_shopping_list_keeps_count_units_separate(self):
        self.add_ingredient(self.onion, "2", "piece")
        self.add_ingredient(self.onion, "3", "clove")
        self.add_ingredient(self.onion, "1", "piece")
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 2)

        quantities = {
            item["unit"]: item["quantity"]
            for item in items
        }

        self.assertEqual(quantities["piece"], Decimal("3.000"))
        self.assertEqual(quantities["clove"], Decimal("3.000"))

    def test_different_ingredient_notes_are_kept_separate(self):
        self.add_ingredient(
            self.chicken, "200", "g", notes="Boneless"
        )
        self.add_ingredient(
            self.chicken, "300", "g", notes="With bones"
        )
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 2)
        self.assertEqual(
            {item["notes"] for item in items},
            {"Boneless", "With bones"},
        )

    def test_shopping_list_returns_empty_list_without_meals(self):
        self.add_ingredient(self.chicken, "500", "g")

        items = build_shopping_list(self.plan)

        self.assertEqual(items, [])

    def test_shopping_list_is_sorted_by_ingredient_name(self):
        self.add_ingredient(self.chicken, "500", "g")
        self.add_ingredient(self.onion, "2", "piece")
        self.add_ingredient(self.oil, "2", "tbsp")
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        names = [item["ingredient"] for item in items]
        self.assertEqual(names, sorted(names, key=str.casefold))

    def test_shopping_list_scales_multiple_meals_independently(self):
        self.add_ingredient(self.chicken, "400", "g")
        self.add_meal(servings=2)
        self.add_meal(servings=1, meal_date=date(2026, 12, 8))

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["quantity"], Decimal("300.000"))

    def test_shopping_list_excludes_recipe_that_became_private(self):
        self.recipe.author = self.other_user
        self.recipe.visibility = Recipe.Visibility.PRIVATE
        self.recipe.save(update_fields=["author", "visibility"])

        self.add_ingredient(self.chicken, "500", "g")
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        self.assertEqual(items, [])

    def test_shopping_list_includes_own_private_recipe(self):
        self.recipe.visibility = Recipe.Visibility.PRIVATE
        self.recipe.save(update_fields=["visibility"])

        self.add_ingredient(self.chicken, "500", "g")
        self.add_meal(servings=4)

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["ingredient"], "Chicken")
        self.assertEqual(items[0]["quantity"], Decimal("500.000"))

    def test_shopping_list_keeps_ingredients_of_deleted_public_recipe(self):
        self.add_ingredient(self.chicken, "500", "g")
        self.add_meal(servings=4)

        self.recipe.deleted_at = timezone.now()
        self.recipe.save(update_fields=["deleted_at"])

        items = build_shopping_list(self.plan)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["ingredient"], "Chicken")
        self.assertEqual(items[0]["quantity"], Decimal("500.000"))
        self.assertEqual(items[0]["unit"], "g")