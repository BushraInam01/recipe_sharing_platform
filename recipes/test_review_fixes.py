from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from planner.models import MealPlanEntry, WeeklyMealPlan
from planner.services import build_shopping_list
from recipes.models import (
    Ingredient,
    Recipe,
    RecipeIngredient,
    SavedRecipe,
)
from recipes.selectors import get_visible_ingredients
from recipes.utils import clean_ingredient_name, normalize_ingredient_name


def make_user(email):
    return CustomUser.objects.create_user(
        email=email, password="StrongPassword123!", full_name="Test User"
    )


def make_recipe(author, title, ingredient_names=(), visibility="public"):
    recipe = Recipe.objects.create(
        author=author,
        title=title,
        description="Test recipe",
        visibility=visibility,
        preparation_time=5,
        cooking_time=5,
        servings=2,
    )
    for name in ingredient_names:
        ingredient, _ = Ingredient.objects.get_or_create(
            normalized_name=normalize_ingredient_name(name),
            defaults={"name": name},
        )
        RecipeIngredient.objects.create(
            recipe=recipe,
            ingredient=ingredient,
            quantity=Decimal(1),
            unit="g",
        )
    return recipe


class IngredientNameNormalisationTests(TestCase):
    def test_whitespace_is_collapsed(self):
        self.assertEqual(clean_ingredient_name("  olive   oil "), "olive oil")

    def test_plural_and_case_give_same_key(self):
        keys = {
            normalize_ingredient_name(name)
            for name in ["Tomato", "tomatoes", " TOMATOES "]
        }
        self.assertEqual(keys, {"tomato"})

    def test_model_save_collapses_spaces_and_normalises(self):
        ingredient = Ingredient.objects.create(name="olive   oil ")
        self.assertEqual(ingredient.name, "olive oil")
        self.assertEqual(ingredient.normalized_name, "olive oil")

    def test_form_reuses_existing_ingredient_for_plural_or_extra_spaces(self):
        user = make_user("author@example.com")
        self.client.force_login(user)

        def create(title, name):
            data = {
                "title": title,
                "description": "d",
                "visibility": "public",
                "preparation_time": 1,
                "cooking_time": 1,
                "servings": 1,
                "ingredients-TOTAL_FORMS": 1,
                "ingredients-INITIAL_FORMS": 0,
                "ingredients-MIN_NUM_FORMS": 1,
                "ingredients-MAX_NUM_FORMS": 50,
                "ingredients-0-ingredient_name": name,
                "ingredients-0-quantity": "1",
                "ingredients-0-unit": "g",
                "steps-TOTAL_FORMS": 1,
                "steps-INITIAL_FORMS": 0,
                "steps-MIN_NUM_FORMS": 1,
                "steps-MAX_NUM_FORMS": 50,
                "steps-0-step_number": 1,
                "steps-0-instruction": "Cook",
            }
            return self.client.post(reverse("recipes:create"), data)

        self.assertEqual(create("One", "Tomato").status_code, 302)
        self.assertEqual(create("Two", "tomatoes").status_code, 302)
        self.assertEqual(create("Three", "  olive   oil").status_code, 302)
        self.assertEqual(create("Four", "olive oil").status_code, 302)

        self.assertEqual(
            sorted(Ingredient.objects.values_list("normalized_name", flat=True)),
            ["olive oil", "tomato"],
        )

    def test_shopping_list_merges_plural_and_spacing_variants(self):
        user = make_user("shopper@example.com")
        first = make_recipe(user, "First", ["Tomato", "olive oil"])
        second = make_recipe(user, "Second", ["tomatoes", "olive  oil"])

        plan = WeeklyMealPlan.objects.create(
            user=user, week_start_date=date(2026, 12, 14)
        )
        for recipe in (first, second):
            MealPlanEntry.objects.create(
                meal_plan=plan,
                recipe=recipe,
                meal_date=date(2026, 12, 14),
                meal_type="lunch",
                servings=recipe.servings,
            )

        items = build_shopping_list(plan)

        self.assertEqual(len(items), 2)
        self.assertTrue(all(item["quantity"] == Decimal(2) for item in items))


class LegacyIngredientMigrationTests(TestCase):
    def test_data_migration_merges_duplicates_and_keeps_recipes(self):
        import importlib

        from django.apps import apps

        migration = importlib.import_module(
            "recipes.migrations.0004_normalize_ingredient_names"
        )
        user = make_user("legacy@example.com")
        recipe_a = make_recipe(user, "A")
        recipe_b = make_recipe(user, "B")

        # Simulate old data created before names were normalised.
        old_a = Ingredient.objects.bulk_create(
            [Ingredient(name="Tomato", normalized_name="tomato")]
        )[0]
        old_b = Ingredient.objects.bulk_create(
            [Ingredient(name="tomatoes", normalized_name="tomatoes")]
        )[0]
        old_c = Ingredient.objects.bulk_create(
            [Ingredient(name="olive  oil", normalized_name="olive  oil")]
        )[0]
        for recipe, ingredient in ((recipe_a, old_a), (recipe_b, old_b)):
            RecipeIngredient.objects.create(
                recipe=recipe, ingredient=ingredient, quantity=1, unit="g"
            )
        RecipeIngredient.objects.create(
            recipe=recipe_a, ingredient=old_c, quantity=1, unit="ml"
        )

        migration.normalize_and_merge_ingredients(apps, None)

        names = sorted(Ingredient.objects.values_list("name", flat=True))
        self.assertEqual(names, ["Tomato", "olive oil"])
        tomato = Ingredient.objects.get(name="Tomato")
        self.assertEqual(RecipeIngredient.objects.filter(ingredient=tomato).count(), 2)


class VisibleIngredientTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.com")
        self.viewer = make_user("viewer@example.com")
        make_recipe(self.owner, "Public dish", ["Rice"])
        make_recipe(self.owner, "Secret dish", ["Grandma secret masala"], "private")
        make_recipe(self.viewer, "Mine", ["Viewer private spice"], "private")
        deleted = make_recipe(self.owner, "Gone", ["Deleted only item"])
        Recipe.objects.filter(pk=deleted.pk).update(deleted_at="2026-01-01T00:00:00Z")

    def names(self, user):
        return set(get_visible_ingredients(user).values_list("name", flat=True))

    def test_other_users_private_ingredients_are_hidden(self):
        names = self.names(self.viewer)
        self.assertIn("Rice", names)
        self.assertIn("Viewer private spice", names)
        self.assertNotIn("Grandma secret masala", names)
        self.assertNotIn("Deleted only item", names)

    def test_owner_sees_own_private_ingredients(self):
        self.assertIn("Grandma secret masala", self.names(self.owner))

    def test_create_page_autocomplete_does_not_leak_private_names(self):
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("recipes:create"))

        self.assertContains(response, "Rice")
        self.assertNotContains(response, "Grandma secret masala")

    def test_edit_page_autocomplete_does_not_leak_private_names(self):
        mine = Recipe.objects.get(title="Mine")
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("recipes:edit", args=[mine.pk]))

        self.assertNotContains(response, "Grandma secret masala")


class UnsaveRedirectTests(TestCase):
    def setUp(self):
        self.author = make_user("author2@example.com")
        self.user = make_user("saver@example.com")
        self.client.force_login(self.user)

    def unsave(self, recipe):
        saved = SavedRecipe.objects.create(user=self.user, recipe=recipe)
        return self.client.post(reverse("recipes:unsave", args=[saved.pk]))

    def test_unsave_public_recipe_goes_back_to_recipe(self):
        recipe = make_recipe(self.author, "Public")
        response = self.unsave(recipe)
        self.assertRedirects(response, reverse("recipes:detail", args=[recipe.pk]))

    def test_unsave_recipe_made_private_goes_to_saved_list(self):
        recipe = make_recipe(self.author, "Was public")
        saved = SavedRecipe.objects.create(user=self.user, recipe=recipe)
        Recipe.objects.filter(pk=recipe.pk).update(visibility="private")

        response = self.client.post(reverse("recipes:unsave", args=[saved.pk]))

        self.assertRedirects(response, reverse("recipes:saved"))
