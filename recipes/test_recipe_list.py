from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from recipes.models import Recipe


class RecipeListViewTests(TestCase):
    def setUp(self):
        self.author = CustomUser.objects.create_user(
            email="author@example.com",
            password="StrongPass123!",
            full_name="Recipe Author",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other@example.com",
            password="StrongPass123!",
            full_name="Other User",
        )

        self.public_recipe = Recipe.objects.create(
            author=self.author,
            title="Public Chicken Curry",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=15,
            cooking_time=30,
            servings=4,
        )

        self.private_recipe = Recipe.objects.create(
            author=self.author,
            title="Private Family Recipe",
            visibility=Recipe.Visibility.PRIVATE,
            preparation_time=10,
            cooking_time=20,
            servings=2,
        )

        self.url = reverse("recipes:list")

    def test_anonymous_user_sees_public_recipes_only(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Chicken Curry")
        self.assertNotContains(response, "Private Family Recipe")

    def test_authenticated_user_sees_public_recipes_only(self):
        self.client.force_login(self.other_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Chicken Curry")
        self.assertNotContains(response, "Private Family Recipe")

    def test_recipe_list_uses_correct_template(self):
        response = self.client.get(self.url)

        self.assertTemplateUsed(
            response,
            "recipes/recipe_list.html",
        )

    def test_recipe_list_contains_only_public_recipes_in_context(self):
        response = self.client.get(self.url)

        recipes = list(response.context["recipes"])

        self.assertIn(self.public_recipe, recipes)
        self.assertNotIn(self.private_recipe, recipes)

    def test_recipe_list_excludes_deleted_public_recipe(self):
        self.public_recipe.deleted_at = timezone.now()
        self.public_recipe.save(update_fields=["deleted_at"])

        response = self.client.get(self.url)

        recipes = list(response.context["recipes"])
        recipe_ids = [recipe.pk for recipe in recipes]

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(self.public_recipe.pk, recipe_ids)
        self.assertNotContains(response, "Public Chicken Curry")
