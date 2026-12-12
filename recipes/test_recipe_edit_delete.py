from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from planner.models import MealPlanEntry, WeeklyMealPlan
from .models import Ingredient, Recipe, RecipeIngredient, RecipeStep


User = get_user_model()


class RecipeEditDeleteTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@example.com",
            full_name="Recipe Owner",
            password="StrongPassword123!",
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            full_name="Other User",
            password="StrongPassword123!",
        )

        self.recipe = Recipe.objects.create(
            author=self.owner,
            title="Chicken Curry",
            description="Original recipe description",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=15,
            cooking_time=30,
            servings=4,
        )

        self.ingredient = Ingredient.objects.create(
            name="Chicken",
            normalized_name="chicken",
        )

        self.recipe_ingredient = RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=self.ingredient,
            quantity=500,
            unit="g",
        )

        self.recipe_step = RecipeStep.objects.create(
            recipe=self.recipe,
            step_number=1,
            instruction="Prepare the chicken.",
        )

        self.edit_url = reverse(
            "recipes:edit",
            kwargs={"pk": self.recipe.pk},
        )
        self.delete_url = reverse(
            "recipes:delete",
            kwargs={"pk": self.recipe.pk},
        )
        self.detail_url = reverse(
            "recipes:detail",
            kwargs={"pk": self.recipe.pk},
        )

    def test_owner_can_open_recipe_edit_page(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Recipe")
        self.assertContains(response, "Chicken")

    def test_other_user_cannot_open_recipe_edit_page(self):
        self.client.force_login(self.other_user)

        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 404)

    def test_anonymous_user_is_redirected_from_edit_page(self):
        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_owner_can_update_recipe_details_ingredients_and_steps(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.edit_url,
            {
                "title": "Updated Chicken Curry",
                "description": "Updated recipe description",
                "visibility": Recipe.Visibility.PUBLIC,
                "preparation_time": 20,
                "cooking_time": 40,
                "servings": 5,

                "ingredients-TOTAL_FORMS": "1",
                "ingredients-INITIAL_FORMS": "1",
                "ingredients-MIN_NUM_FORMS": "1",
                "ingredients-MAX_NUM_FORMS": "50",
                "ingredients-0-id": str(self.recipe_ingredient.pk),
                "ingredients-0-ingredient_name": "Tomato",
                "ingredients-0-quantity": "2",
                "ingredients-0-unit": "g",
                "ingredients-0-notes": "",

                "steps-TOTAL_FORMS": "1",
                "steps-INITIAL_FORMS": "1",
                "steps-MIN_NUM_FORMS": "1",
                "steps-MAX_NUM_FORMS": "50",
                "steps-0-id": str(self.recipe_step.pk),
                "steps-0-step_number": "1",
                "steps-0-instruction": "Cook the updated ingredients.",
            },
        )

        self.assertRedirects(response, self.detail_url)

        self.recipe.refresh_from_db()
        self.recipe_ingredient.refresh_from_db()
        self.recipe_step.refresh_from_db()

        self.assertEqual(self.recipe.title, "Updated Chicken Curry")
        self.assertEqual(
            self.recipe.description,
            "Updated recipe description",
        )
        self.assertEqual(self.recipe.servings, 5)

        self.assertEqual(
            self.recipe_ingredient.ingredient.name,
            "Tomato",
        )
        self.assertEqual(self.recipe_ingredient.quantity, 2)

        self.assertEqual(
            self.recipe_step.instruction,
            "Cook the updated ingredients.",
        )

    def test_other_user_cannot_delete_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Recipe.objects.filter(pk=self.recipe.pk).exists()
        )

    def test_owner_can_open_recipe_delete_confirmation(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.delete_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete Recipe?")
        self.assertContains(response, self.recipe.title)

    def test_owner_can_delete_recipe(self):
        self.client.force_login(self.owner)

        response = self.client.post(self.delete_url)

        self.assertRedirects(
            response,
            reverse("recipes:my-recipes"),
        )
        self.assertFalse(
            Recipe.objects.filter(pk=self.recipe.pk).exists()
        )

    def test_recipe_used_in_meal_plan_cannot_be_deleted(self):
        self.client.force_login(self.owner)

        week_start = date(2026, 12, 14)

        meal_plan = WeeklyMealPlan.objects.create(
            user=self.owner,
            week_start_date=week_start,
        )

        MealPlanEntry.objects.create(
            meal_plan=meal_plan,
            recipe=self.recipe,
            meal_date=week_start,
            meal_type="breakfast",
            servings=2,
        )

        response = self.client.post(self.delete_url)

        self.assertRedirects(response, self.detail_url)

        self.assertTrue(
            Recipe.objects.filter(pk=self.recipe.pk).exists()
        )

        stored_messages = list(get_messages(response.wsgi_request))

        self.assertTrue(
            any(
                "cannot be deleted" in message.message
                for message in stored_messages
            )
        )

    def test_recipe_owner_sees_edit_and_delete_buttons_on_detail_page(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.edit_url)
        self.assertContains(response, self.delete_url)
        self.assertContains(response, "Edit")
        self.assertContains(response, "Delete")

    def test_other_user_does_not_see_edit_and_delete_buttons(self):
        self.client.force_login(self.other_user)

        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.edit_url)
        self.assertNotContains(response, self.delete_url)

    def test_anonymous_user_does_not_see_edit_and_delete_buttons(self):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.edit_url)
        self.assertNotContains(response, self.delete_url)
        self.assertContains(response, "Print Recipe")
