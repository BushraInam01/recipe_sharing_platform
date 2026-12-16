from datetime import date

from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from recipes.models import Recipe, SavedRecipe

from .forms import MealPlanEntryForm
from .models import WeeklyMealPlan


class MealRecipePickerTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="planner@example.com",
            password="StrongPassword123!",
            full_name="Planner",
        )
        self.other = CustomUser.objects.create_user(
            email="chef@example.com",
            password="StrongPassword123!",
            full_name="Chef",
        )
        self.plan = WeeklyMealPlan.objects.create(
            user=self.user, week_start_date=date(2026, 12, 14)
        )

        def recipe(author, title, visibility="public"):
            return Recipe.objects.create(
                author=author,
                title=title,
                description="d",
                visibility=visibility,
                preparation_time=1,
                cooking_time=1,
            )

        self.mine = recipe(self.user, "My own pasta")
        self.saved = recipe(self.other, "Saved curry")
        SavedRecipe.objects.create(user=self.user, recipe=self.saved)
        self.public = recipe(self.other, "Public biryani")
        self.private = recipe(self.other, "Secret stew", "private")

        self.client.force_login(self.user)
        self.url = reverse("planner:add-meal", args=[self.plan.pk])

    def test_dropdown_lists_own_and_saved_recipes_only_by_default(self):
        response = self.client.get(self.url)

        self.assertContains(response, "My own pasta")
        self.assertContains(response, "Saved curry")
        self.assertNotContains(response, "Public biryani")
        self.assertNotContains(response, "Secret stew")

    def test_search_adds_matching_public_recipes(self):
        response = self.client.get(self.url, {"q": "biryani"})

        self.assertContains(response, "Public biryani")
        self.assertNotContains(response, "Secret stew")

    def test_search_never_reveals_private_recipes(self):
        response = self.client.get(self.url, {"q": "stew"})

        self.assertNotContains(response, "Secret stew")

    def test_any_visible_public_recipe_can_still_be_submitted(self):
        response = self.client.post(
            self.url,
            {
                "recipe": self.public.pk,
                "meal_date": "2026-12-15",
                "meal_type": "dinner",
                "servings": 2,
            },
        )

        self.assertEqual(response.status_code, 302)

    def test_private_recipe_of_another_user_is_rejected(self):
        form = MealPlanEntryForm(
            {
                "recipe": self.private.pk,
                "meal_date": "2026-12-15",
                "meal_type": "dinner",
                "servings": 2,
            },
            user=self.user,
            meal_plan=self.plan,
        )

        self.assertFalse(form.is_valid())

    def test_search_box_is_rendered_and_preserves_query(self):
        response = self.client.get(self.url, {"q": "biryani"})

        self.assertContains(response, 'name="q"')
        self.assertContains(response, 'value="biryani"')
        self.assertContains(response, "Find a Recipe")

    def test_search_results_preserve_selected_recipe_servings(self):
        self.public.servings = 4
        self.public.save(update_fields=["servings"])

        response = self.client.get(
            self.url,
            {"q": "biryani"},
        )

        self.assertContains(
            response,
            f'<option value="{self.public.pk}" data-servings="4">',
            html=False,
        )
