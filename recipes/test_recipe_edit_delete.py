from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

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

    def get_valid_edit_data(self, step_data):
        step_indexes = [
            int(key.split("-")[1])
            for key in step_data
            if key.startswith("steps-")
            and key.split("-")[1].isdigit()
        ]
        total_step_forms = max(step_indexes, default=-1) + 1

        data = {
            "title": "Chicken Curry",
            "description": "Original recipe description",
            "visibility": Recipe.Visibility.PUBLIC,
            "preparation_time": 15,
            "cooking_time": 30,
            "servings": 4,

            "ingredients-TOTAL_FORMS": "1",
            "ingredients-INITIAL_FORMS": "1",
            "ingredients-MIN_NUM_FORMS": "1",
            "ingredients-MAX_NUM_FORMS": "50",
            "ingredients-0-id": str(self.recipe_ingredient.pk),
            "ingredients-0-ingredient_name": "Chicken",
            "ingredients-0-quantity": "500",
            "ingredients-0-unit": "g",
            "ingredients-0-notes": "",

            "steps-TOTAL_FORMS": str(total_step_forms),
            "steps-INITIAL_FORMS": str(
                RecipeStep.objects.filter(recipe=self.recipe).count()
            ),
            "steps-MIN_NUM_FORMS": "1",
            "steps-MAX_NUM_FORMS": "50",
        }

        data.update(step_data)
        return data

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

        updated_step = RecipeStep.objects.get(recipe=self.recipe)
        self.assertEqual(
            updated_step.instruction,
            "Cook the updated ingredients.",
        )

    def test_owner_can_reorder_recipe_steps(self):
        second_step = RecipeStep.objects.create(
            recipe=self.recipe,
            step_number=2,
            instruction="Cook the chicken.",
        )

        self.client.force_login(self.owner)

        response = self.client.post(
            self.edit_url,
            self.get_valid_edit_data(
                {
                    "steps-0-id": str(self.recipe_step.pk),
                    "steps-0-step_number": "2",
                    "steps-0-instruction": "Prepare the chicken.",

                    "steps-1-id": str(second_step.pk),
                    "steps-1-step_number": "1",
                    "steps-1-instruction": "Cook the chicken.",
                }
            ),
        )

        self.assertRedirects(response, self.detail_url)

        saved_steps = list(
            self.recipe.steps.order_by("step_number").values_list(
                "step_number",
                "instruction",
            )
        )

        self.assertEqual(
            saved_steps,
            [
                (1, "Cook the chicken."),
                (2, "Prepare the chicken."),
            ],
        )

    def test_deleting_first_step_renumbers_remaining_steps(self):
        second_step = RecipeStep.objects.create(
            recipe=self.recipe,
            step_number=2,
            instruction="Cook the chicken.",
        )
        third_step = RecipeStep.objects.create(
            recipe=self.recipe,
            step_number=3,
            instruction="Serve the chicken.",
        )

        self.client.force_login(self.owner)

        response = self.client.post(
            self.edit_url,
            self.get_valid_edit_data(
                {
                    "steps-0-id": str(self.recipe_step.pk),
                    "steps-0-step_number": "1",
                    "steps-0-instruction": "Prepare the chicken.",
                    "steps-0-DELETE": "on",

                    "steps-1-id": str(second_step.pk),
                    "steps-1-step_number": "1",
                    "steps-1-instruction": "Cook the chicken.",

                    "steps-2-id": str(third_step.pk),
                    "steps-2-step_number": "2",
                    "steps-2-instruction": "Serve the chicken.",
                }
            ),
        )

        self.assertRedirects(response, self.detail_url)

        saved_steps = list(
            self.recipe.steps.order_by("step_number").values_list(
                "step_number",
                "instruction",
            )
        )

        self.assertEqual(
            saved_steps,
            [
                (1, "Cook the chicken."),
                (2, "Serve the chicken."),
            ],
        )

    def test_duplicate_submitted_step_numbers_are_normalized(self):
        second_step = RecipeStep.objects.create(
            recipe=self.recipe,
            step_number=2,
            instruction="Cook the chicken.",
        )

        self.client.force_login(self.owner)

        response = self.client.post(
            self.edit_url,
            self.get_valid_edit_data(
                {
                    "steps-0-id": str(self.recipe_step.pk),
                    "steps-0-step_number": "1",
                    "steps-0-instruction": "Prepare the chicken.",

                    "steps-1-id": str(second_step.pk),
                    "steps-1-step_number": "1",
                    "steps-1-instruction": "Cook the chicken.",
                }
            ),
        )

        self.assertRedirects(response, self.detail_url)

        saved_steps = list(
            self.recipe.steps.order_by("step_number").values_list(
                "step_number",
                "instruction",
            )
        )

        self.assertEqual(
            saved_steps,
            [
                (1, "Prepare the chicken."),
                (2, "Cook the chicken."),
            ],
        )

    def test_other_user_cannot_delete_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Recipe.objects.filter(pk=self.recipe.pk).exists()
        )
        self.assertIsNone(self.recipe.deleted_at)

    def test_owner_can_open_recipe_delete_confirmation(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.delete_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete Recipe?")
        self.assertContains(response, self.recipe.title)

    def test_owner_can_delete_recipe_using_soft_delete(self):
        self.client.force_login(self.owner)

        response = self.client.post(self.delete_url)

        self.assertRedirects(
            response,
            reverse("recipes:my-recipes"),
        )

        self.recipe.refresh_from_db()

        self.assertIsNotNone(self.recipe.deleted_at)
        self.assertTrue(
            Recipe.objects.filter(pk=self.recipe.pk).exists()
        )

    def test_owner_can_delete_recipe_used_in_own_meal_plan(self):
        self.client.force_login(self.owner)

        week_start = date(2026, 12, 14)

        meal_plan = WeeklyMealPlan.objects.create(
            user=self.owner,
            week_start_date=week_start,
        )

        entry = MealPlanEntry.objects.create(
            meal_plan=meal_plan,
            recipe=self.recipe,
            meal_date=week_start,
            meal_type="breakfast",
            servings=2,
        )

        response = self.client.post(self.delete_url)

        self.assertRedirects(
            response,
            reverse("recipes:my-recipes"),
        )

        self.recipe.refresh_from_db()

        self.assertIsNotNone(self.recipe.deleted_at)
        self.assertTrue(
            MealPlanEntry.objects.filter(pk=entry.pk).exists()
        )

    def test_owner_can_delete_recipe_used_in_another_users_meal_plan(self):
        self.client.force_login(self.owner)

        week_start = date(2026, 12, 14)

        other_plan = WeeklyMealPlan.objects.create(
            user=self.other_user,
            week_start_date=week_start,
        )

        entry = MealPlanEntry.objects.create(
            meal_plan=other_plan,
            recipe=self.recipe,
            meal_date=week_start,
            meal_type="lunch",
            servings=2,
        )

        response = self.client.post(self.delete_url)

        self.assertRedirects(
            response,
            reverse("recipes:my-recipes"),
        )

        self.recipe.refresh_from_db()

        self.assertIsNotNone(self.recipe.deleted_at)
        self.assertTrue(
            Recipe.objects.filter(pk=self.recipe.pk).exists()
        )
        self.assertTrue(
            MealPlanEntry.objects.filter(
                pk=entry.pk,
                meal_plan=other_plan,
                recipe=self.recipe,
            ).exists()
        )

    def test_deleted_recipe_detail_page_returns_404(self):
        self.recipe.deleted_at = timezone.now()
        self.recipe.save(update_fields=["deleted_at"])

        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 404)

    def test_owner_cannot_edit_deleted_recipe(self):
        self.recipe.deleted_at = timezone.now()
        self.recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.owner)

        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 404)

    def test_owner_cannot_delete_already_deleted_recipe_again(self):
        self.recipe.deleted_at = timezone.now()
        self.recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.owner)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 404)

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