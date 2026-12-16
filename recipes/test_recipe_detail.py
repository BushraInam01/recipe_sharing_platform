from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

from .models import Ingredient, Recipe, RecipeIngredient, RecipeStep


class RecipeDetailViewTests(TestCase):
    def setUp(self):
        self.owner = CustomUser.objects.create_user(
            email="owner@example.com",
            full_name="Recipe Owner",
            password="StrongPassword@123",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other@example.com",
            full_name="Other User",
            password="StrongPassword@123",
        )

        self.public_recipe = self.create_recipe(
            author=self.owner,
            title="Public Chicken Curry",
            visibility=Recipe.Visibility.PUBLIC,
        )

        self.private_recipe = self.create_recipe(
            author=self.owner,
            title="Private Family Recipe",
            visibility=Recipe.Visibility.PRIVATE,
        )

    def create_recipe(self, author, title, visibility):
        return Recipe.objects.create(
            author=author,
            title=title,
            description=f"{title} description.",
            visibility=visibility,
            preparation_time=15,
            cooking_time=30,
            servings=4,
        )

    def test_anonymous_user_can_view_public_recipe(self):
        response = self.client.get(
            reverse("recipes:detail", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Chicken Curry")

    def test_another_user_can_view_public_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("recipes:detail", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Chicken Curry")

    def test_owner_can_view_their_private_recipe(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse("recipes:detail", args=[self.private_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Private Family Recipe")

    def test_another_user_cannot_view_private_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("recipes:detail", args=[self.private_recipe.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotIn(
            b"Private Family Recipe",
            response.content,
        )

    def test_anonymous_user_cannot_view_private_recipe(self):
        response = self.client.get(
            reverse("recipes:detail", args=[self.private_recipe.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotIn(
            b"Private Family Recipe",
            response.content,
        )

    def test_recipe_detail_displays_ingredients_and_instructions(self):
        ingredient = Ingredient.objects.create(name="Chicken")

        RecipeIngredient.objects.create(
            recipe=self.public_recipe,
            ingredient=ingredient,
            quantity=500,
            unit=RecipeIngredient.Unit.GRAM,
        )

        RecipeStep.objects.create(
            recipe=self.public_recipe,
            step_number=1,
            instruction="Cook the chicken thoroughly.",
        )

        response = self.client.get(
            reverse("recipes:detail", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chicken")
        self.assertContains(
            response,
            "Cook the chicken thoroughly.",
        )

    def test_public_recipe_displays_print_button(self):
        response = self.client.get(
            reverse("recipes:detail", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Print Recipe")
        self.assertContains(response, "window.print()")

    def test_recipe_detail_contains_print_specific_css(self):
        response = self.client.get(
            reverse("recipes:detail", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "@media print")
        self.assertContains(response, ".no-print")
