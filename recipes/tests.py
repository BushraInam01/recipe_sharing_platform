from decimal import Decimal

from django.contrib import admin
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

from .admin import (
    IngredientAdmin,
    RecipeAdmin,
    RecipeIngredientAdmin,
    RecipeStepAdmin,
    SavedRecipeAdmin,
)
from .models import (
    Ingredient,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    SavedRecipe,
)


class RecipeModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="recipeuser@example.com",
            full_name="Recipe User",
            password="StrongPassword@123",
        )

    def create_recipe(self, **kwargs):
        defaults = {
            "author": self.user,
            "title": "Chicken Curry",
            "description": "A simple chicken curry recipe.",
            "preparation_time": 15,
            "cooking_time": 30,
            "servings": 4,
            "visibility": Recipe.Visibility.PUBLIC,
        }
        defaults.update(kwargs)
        return Recipe.objects.create(**defaults)

    def test_recipe_is_created_with_correct_author(self):
        recipe = self.create_recipe()

        self.assertEqual(recipe.author, self.user)
        self.assertEqual(recipe.title, "Chicken Curry")

    def test_recipe_defaults_to_public_visibility(self):
        recipe = self.create_recipe()

        self.assertEqual(
            recipe.visibility,
            Recipe.Visibility.PUBLIC,
        )

    def test_private_recipe_can_be_created(self):
        recipe = self.create_recipe(
            visibility=Recipe.Visibility.PRIVATE,
        )

        self.assertEqual(
            recipe.visibility,
            Recipe.Visibility.PRIVATE,
        )

    def test_recipe_cannot_have_zero_servings(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_recipe(servings=0)

    def test_recipe_cannot_fork_itself(self):
        recipe = self.create_recipe()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Recipe.objects.filter(pk=recipe.pk).update(
                    parent_recipe=recipe,
                )


class IngredientModelTests(TestCase):
    def test_ingredient_name_is_normalized(self):
        ingredient = Ingredient.objects.create(
            name="  Onion  ",
        )

        self.assertEqual(ingredient.name, "Onion")
        self.assertEqual(ingredient.normalized_name, "onion")

    def test_duplicate_normalized_name_is_rejected(self):
        Ingredient.objects.create(name="Onion")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Ingredient.objects.create(name="onion")

    def test_database_rejects_case_insensitive_duplicate(self):
        Ingredient.objects.create(name="Onion")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Ingredient.objects.bulk_create([
                    Ingredient(
                        name="ONION",
                        normalized_name="different-value",
                    )
                ])


class RecipeIngredientModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="ingredientuser@example.com",
            full_name="Ingredient User",
            password="StrongPassword@123",
        )

        self.recipe = Recipe.objects.create(
            author=self.user,
            title="Potato Curry",
            description="Potato curry recipe.",
            preparation_time=10,
            cooking_time=20,
            servings=3,
        )

        self.ingredient = Ingredient.objects.create(
            name="Potato",
        )

    def test_recipe_ingredient_is_created(self):
        recipe_ingredient = RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=self.ingredient,
            quantity=Decimal("500.000"),
            unit=RecipeIngredient.Unit.GRAM,
        )

        self.assertEqual(recipe_ingredient.recipe, self.recipe)
        self.assertEqual(
            recipe_ingredient.ingredient,
            self.ingredient,
        )

    def test_same_ingredient_can_have_multiple_entries(self):
        RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=self.ingredient,
            quantity=Decimal("100.000"),
            unit=RecipeIngredient.Unit.GRAM,
            notes="For the first cooking stage.",
        )

        RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=self.ingredient,
            quantity=Decimal("50.000"),
            unit=RecipeIngredient.Unit.GRAM,
            notes="For garnishing.",
        )

        self.assertEqual(
            RecipeIngredient.objects.filter(
                recipe=self.recipe,
                ingredient=self.ingredient,
            ).count(),
            2,
        )

    def test_zero_quantity_is_rejected_by_database(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RecipeIngredient.objects.create(
                    recipe=self.recipe,
                    ingredient=self.ingredient,
                    quantity=Decimal("0"),
                    unit=RecipeIngredient.Unit.GRAM,
                )


class RecipeStepModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="stepuser@example.com",
            full_name="Step User",
            password="StrongPassword@123",
        )

        self.recipe = Recipe.objects.create(
            author=self.user,
            title="Simple Rice",
            description="Rice cooking instructions.",
            preparation_time=5,
            cooking_time=20,
            servings=2,
        )

    def test_recipe_step_is_created(self):
        step = RecipeStep.objects.create(
            recipe=self.recipe,
            step_number=1,
            instruction="Wash the rice.",
        )

        self.assertEqual(step.step_number, 1)
        self.assertEqual(step.recipe, self.recipe)

    def test_duplicate_step_number_is_rejected(self):
        RecipeStep.objects.create(
            recipe=self.recipe,
            step_number=1,
            instruction="Wash the rice.",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                RecipeStep.objects.create(
                    recipe=self.recipe,
                    step_number=1,
                    instruction="Boil the rice.",
                )


class SavedRecipeModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="saveuser@example.com",
            full_name="Save User",
            password="StrongPassword@123",
        )

        self.recipe = Recipe.objects.create(
            author=self.user,
            title="Vegetable Soup",
            description="A simple vegetable soup.",
            preparation_time=10,
            cooking_time=25,
            servings=2,
        )

    def test_user_can_save_recipe(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.user,
            recipe=self.recipe,
        )

        self.assertEqual(saved_recipe.user, self.user)
        self.assertEqual(saved_recipe.recipe, self.recipe)

    def test_duplicate_saved_recipe_is_rejected(self):
        SavedRecipe.objects.create(
            user=self.user,
            recipe=self.recipe,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SavedRecipe.objects.create(
                    user=self.user,
                    recipe=self.recipe,
                )


class RecipeAdminTests(TestCase):
    def test_all_recipe_models_are_registered(self):
        expected_models = (
            Recipe,
            Ingredient,
            RecipeIngredient,
            RecipeStep,
            SavedRecipe,
        )

        for model in expected_models:
            with self.subTest(model=model.__name__):
                self.assertIn(model, admin.site._registry)

    def test_recipe_admin_uses_correct_configuration(self):
        recipe_admin = admin.site._registry[Recipe]

        self.assertIsInstance(recipe_admin, RecipeAdmin)
        self.assertEqual(
            recipe_admin.inlines,
            (
                recipe_admin.inlines[0],
                recipe_admin.inlines[1],
            ),
        )
        self.assertEqual(
            len(recipe_admin.inlines),
            2,
        )

    def test_recipe_admin_has_ingredient_and_step_inlines(self):
        recipe_admin = admin.site._registry[Recipe]

        inline_models = {
            inline.model for inline in recipe_admin.inlines
        }

        self.assertEqual(
            inline_models,
            {RecipeIngredient, RecipeStep},
        )

    def test_individual_admin_classes_are_registered(self):
        self.assertIsInstance(
            admin.site._registry[Ingredient],
            IngredientAdmin,
        )

        self.assertIsInstance(
            admin.site._registry[RecipeIngredient],
            RecipeIngredientAdmin,
        )

        self.assertIsInstance(
            admin.site._registry[RecipeStep],
            RecipeStepAdmin,
        )

        self.assertIsInstance(
            admin.site._registry[SavedRecipe],
            SavedRecipeAdmin,
        )


class RecipeAdminIntegrationTests(TestCase):
    def setUp(self):
        self.admin_user = CustomUser.objects.create_superuser(
            email="recipeadmin@example.com",
            full_name="Recipe Admin",
            password="StrongAdminPassword@123",
        )

        self.client.force_login(self.admin_user)

    def test_recipe_admin_add_page_loads(self):
        response = self.client.get(
            reverse("admin:recipes_recipe_add")
        )

        self.assertEqual(response.status_code, 200)

    def test_ingredient_admin_page_loads(self):
        response = self.client.get(
            reverse("admin:recipes_ingredient_changelist")
        )

        self.assertEqual(response.status_code, 200)
