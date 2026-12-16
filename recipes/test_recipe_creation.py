from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

from .models import Ingredient, Recipe, RecipeIngredient, RecipeStep


class RecipeCreationViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="creator@example.com",
            full_name="Recipe Creator",
            password="StrongPassword@123",
        )
        self.url = reverse("recipes:create")

    def valid_recipe_data(self):
        return {
            "title": "Chicken Curry",
            "description": "A delicious chicken curry.",
            "visibility": Recipe.Visibility.PUBLIC,
            "preparation_time": 15,
            "cooking_time": 30,
            "servings": 4,
            "ingredients-TOTAL_FORMS": "1",
            "ingredients-INITIAL_FORMS": "0",
            "ingredients-MIN_NUM_FORMS": "1",
            "ingredients-MAX_NUM_FORMS": "50",
            "ingredients-0-ingredient_name": "Onion",
            "ingredients-0-quantity": "200",
            "ingredients-0-unit": "g",
            "ingredients-0-notes": "",
            "steps-TOTAL_FORMS": "1",
            "steps-INITIAL_FORMS": "0",
            "steps-MIN_NUM_FORMS": "1",
            "steps-MAX_NUM_FORMS": "50",
            "steps-0-step_number": "1",
            "steps-0-instruction": "Chop the onions.",
        }

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_authenticated_user_can_open_recipe_form(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "recipes/recipe_form.html")

    def test_user_can_create_recipe_with_ingredient_and_step(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, self.valid_recipe_data())

        self.assertRedirects(
            response,
            reverse("recipes:my-recipes"),
        )

        recipe = Recipe.objects.get(title="Chicken Curry")

        self.assertEqual(recipe.author, self.user)
        self.assertEqual(recipe.recipe_ingredients.count(), 1)
        self.assertEqual(recipe.steps.count(), 1)

        ingredient_entry = recipe.recipe_ingredients.first()
        self.assertEqual(ingredient_entry.ingredient.name, "Onion")
        self.assertEqual(ingredient_entry.quantity, 200)

        step = recipe.steps.first()
        self.assertEqual(step.step_number, 1)
        self.assertEqual(step.instruction, "Chop the onions.")

    def test_recipe_author_is_always_the_logged_in_user(self):
        self.client.force_login(self.user)

        data = self.valid_recipe_data()
        data["author"] = "99999"

        self.client.post(self.url, data)

        recipe = Recipe.objects.get(title="Chicken Curry")
        self.assertEqual(recipe.author, self.user)

    def test_recipe_is_not_created_without_ingredients(self):
        self.client.force_login(self.user)

        data = self.valid_recipe_data()
        data["ingredients-TOTAL_FORMS"] = "0"

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Recipe.objects.count(), 0)

    def test_recipe_is_not_created_without_steps(self):
        self.client.force_login(self.user)

        data = self.valid_recipe_data()
        data["steps-TOTAL_FORMS"] = "0"

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Recipe.objects.count(), 0)

    def test_invalid_ingredient_quantity_prevents_creation(self):
        self.client.force_login(self.user)

        data = self.valid_recipe_data()
        data["ingredients-0-quantity"] = "0"

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Recipe.objects.count(), 0)
        self.assertEqual(Ingredient.objects.count(), 0)

    def test_invalid_step_number_prevents_creation(self):
        self.client.force_login(self.user)

        data = self.valid_recipe_data()
        data["steps-0-step_number"] = "0"

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Recipe.objects.count(), 0)

    def test_invalid_step_form_does_not_leave_partial_ingredient(self):
        self.client.force_login(self.user)

        data = self.valid_recipe_data()
        data["steps-0-instruction"] = ""

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Recipe.objects.count(), 0)
        self.assertEqual(Ingredient.objects.count(), 0)
        self.assertEqual(RecipeIngredient.objects.count(), 0)
        self.assertEqual(RecipeStep.objects.count(), 0)

    def test_private_recipe_can_be_created(self):
        self.client.force_login(self.user)

        data = self.valid_recipe_data()
        data["visibility"] = Recipe.Visibility.PRIVATE

        self.client.post(self.url, data)

        recipe = Recipe.objects.get(title="Chicken Curry")
        self.assertEqual(recipe.visibility, Recipe.Visibility.PRIVATE)
        self.assertEqual(recipe.author, self.user)
