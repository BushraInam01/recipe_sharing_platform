from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from planner.models import MealPlanEntry, WeeklyMealPlan
from recipes.models import Ingredient, Recipe, RecipeIngredient


User = get_user_model()


class ShoppingListExportTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@example.com",
            password="StrongPassword123!",
            full_name="Recipe Owner",
        )

        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword123!",
            full_name="Other User",
        )

        self.meal_plan = WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=date(2026, 12, 7),
        )

        self.recipe = Recipe.objects.create(
            author=self.user,
            title="Chicken Curry",
            description="Homemade chicken curry.",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=15,
            cooking_time=30,
            servings=4,
        )

        self.ingredient = Ingredient.objects.create(
            name="Chicken",
            normalized_name="chicken",
        )

        RecipeIngredient.objects.create(
            recipe=self.recipe,
            ingredient=self.ingredient,
            quantity=Decimal("500"),
            unit="g",
        )

        MealPlanEntry.objects.create(
            meal_plan=self.meal_plan,
            recipe=self.recipe,
            meal_date=date(2026, 12, 7),
            meal_type=MealPlanEntry.MealType.LUNCH,
            servings=4,
        )

        self.shopping_list_url = reverse(
            "planner:shopping-list",
            kwargs={"plan_pk": self.meal_plan.pk},
        )

        self.txt_url = reverse(
            "planner:shopping-list-txt",
            kwargs={"plan_pk": self.meal_plan.pk},
        )

        self.pdf_url = reverse(
            "planner:shopping-list-pdf",
            kwargs={"plan_pk": self.meal_plan.pk},
        )

    def make_recipe_private_to_another_user(self):
        self.recipe.author = self.other_user
        self.recipe.visibility = Recipe.Visibility.PRIVATE
        self.recipe.save(update_fields=["author", "visibility"])

    def make_recipe_deleted(self):
        self.recipe.deleted_at = timezone.now()
        self.recipe.save(update_fields=["deleted_at"])

    def test_shopping_list_page_displays_ingredients(self):
        self.client.force_login(self.user)

        response = self.client.get(self.shopping_list_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chicken")
        self.assertContains(response, "500")
        self.assertContains(response, "Download TXT")
        self.assertContains(response, "Download PDF")

    def test_txt_export_contains_shopping_list(self):
        self.client.force_login(self.user)

        response = self.client.get(self.txt_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "text/plain; charset=utf-8",
        )
        self.assertIn(
            "attachment;",
            response["Content-Disposition"],
        )
        self.assertIn(
            "Chicken: 500 g",
            response.content.decode("utf-8"),
        )

    def test_txt_export_contains_week_start_date(self):
        self.client.force_login(self.user)

        response = self.client.get(self.txt_url)

        self.assertContains(
            response,
            "Week starting: 2026-12-07",
        )

    def test_pdf_export_returns_valid_pdf_response(self):
        self.client.force_login(self.user)

        response = self.client.get(self.pdf_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn(
            "attachment;",
            response["Content-Disposition"],
        )
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_shopping_list_hides_recipe_that_became_private(self):
        self.make_recipe_private_to_another_user()
        self.client.force_login(self.user)

        response = self.client.get(self.shopping_list_url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Chicken")

    def test_txt_export_excludes_recipe_that_became_private(self):
        self.make_recipe_private_to_another_user()
        self.client.force_login(self.user)

        response = self.client.get(self.txt_url)

        self.assertEqual(response.status_code, 200)

        content = response.content.decode("utf-8")
        self.assertNotIn("Chicken", content)
        self.assertIn(
            "No ingredients in this shopping list.",
            content,
        )

    def test_pdf_export_succeeds_when_recipe_becomes_private(self):
        self.make_recipe_private_to_another_user()
        self.client.force_login(self.user)

        response = self.client.get(self.pdf_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_shopping_list_preserves_deleted_public_recipe_ingredients(self):
        self.make_recipe_deleted()
        self.client.force_login(self.user)

        response = self.client.get(self.shopping_list_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chicken")
        self.assertContains(response, "500")

    def test_txt_export_preserves_deleted_public_recipe_ingredients(self):
        self.make_recipe_deleted()
        self.client.force_login(self.user)

        response = self.client.get(self.txt_url)

        self.assertEqual(response.status_code, 200)

        content = response.content.decode("utf-8")
        self.assertIn("Chicken: 500 g", content)

    def test_pdf_export_succeeds_with_deleted_public_recipe(self):
        self.make_recipe_deleted()
        self.client.force_login(self.user)

        response = self.client.get(self.pdf_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_anonymous_user_cannot_view_shopping_list(self):
        response = self.client.get(self.shopping_list_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_anonymous_user_cannot_download_txt(self):
        response = self.client.get(self.txt_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_anonymous_user_cannot_download_pdf(self):
        response = self.client.get(self.pdf_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_other_user_cannot_view_or_export_another_users_plan(self):
        self.client.force_login(self.other_user)

        urls = [
            self.shopping_list_url,
            self.txt_url,
            self.pdf_url,
        ]

        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)