from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import CustomUser
from .models import Ingredient, Recipe, RecipeIngredient, RecipeStep


class RecipeForkTests(TestCase):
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

        self.chicken = Ingredient.objects.create(name="Chicken")
        self.onion = Ingredient.objects.create(name="Onion")

        RecipeIngredient.objects.create(
            recipe=self.public_recipe,
            ingredient=self.chicken,
            quantity=500,
            unit=RecipeIngredient.Unit.GRAM,
            notes="Boneless chicken",
        )

        RecipeIngredient.objects.create(
            recipe=self.public_recipe,
            ingredient=self.onion,
            quantity=2,
            unit=RecipeIngredient.Unit.PIECE,
            notes="Finely chopped",
        )

        RecipeStep.objects.create(
            recipe=self.public_recipe,
            step_number=1,
            instruction="Heat oil in a cooking pot.",
        )

        RecipeStep.objects.create(
            recipe=self.public_recipe,
            step_number=2,
            instruction="Add chicken and cook thoroughly.",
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

    def test_anonymous_user_cannot_fork_recipe(self):
        response = self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
        self.assertEqual(Recipe.objects.count(), 2)

    def test_get_request_cannot_fork_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 405)
        self.assertEqual(Recipe.objects.count(), 2)

    def test_authenticated_user_can_fork_public_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 302)

        forked_recipe = Recipe.objects.get(author=self.other_user)

        self.assertRedirects(
            response,
            reverse("recipes:detail", args=[forked_recipe.pk]),
            fetch_redirect_response=False,
        )

        self.assertEqual(
            forked_recipe.parent_recipe,
            self.public_recipe,
        )
        self.assertEqual(
            forked_recipe.visibility,
            Recipe.Visibility.PRIVATE,
        )

    def test_owner_can_fork_their_own_private_recipe(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("recipes:fork", args=[self.private_recipe.pk])
        )

        self.assertEqual(response.status_code, 302)

        forked_recipe = Recipe.objects.get(
            author=self.owner,
            parent_recipe=self.private_recipe,
        )

        self.assertEqual(
            forked_recipe.visibility,
            Recipe.Visibility.PRIVATE,
        )

    def test_another_user_cannot_fork_private_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:fork", args=[self.private_recipe.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Recipe.objects.count(), 2)

    def test_fork_copies_recipe_details(self):
        self.client.force_login(self.other_user)

        self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        forked_recipe = Recipe.objects.get(author=self.other_user)

        self.assertEqual(forked_recipe.title, self.public_recipe.title)
        self.assertEqual(
            forked_recipe.description,
            self.public_recipe.description,
        )
        self.assertEqual(
            forked_recipe.preparation_time,
            self.public_recipe.preparation_time,
        )
        self.assertEqual(
            forked_recipe.cooking_time,
            self.public_recipe.cooking_time,
        )
        self.assertEqual(
            forked_recipe.servings,
            self.public_recipe.servings,
        )

    def test_fork_copies_all_ingredients_and_notes(self):
        self.client.force_login(self.other_user)

        self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        forked_recipe = Recipe.objects.get(author=self.other_user)

        original_ingredients = list(
            self.public_recipe.recipe_ingredients.order_by("id")
        )
        forked_ingredients = list(
            forked_recipe.recipe_ingredients.order_by("id")
        )

        self.assertEqual(len(forked_ingredients), 2)

        for original, copied in zip(
            original_ingredients,
            forked_ingredients,
        ):
            self.assertEqual(copied.ingredient, original.ingredient)
            self.assertEqual(copied.quantity, original.quantity)
            self.assertEqual(copied.unit, original.unit)
            self.assertEqual(copied.notes, original.notes)
            self.assertNotEqual(copied.pk, original.pk)

    def test_fork_copies_all_cooking_steps(self):
        self.client.force_login(self.other_user)

        self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        forked_recipe = Recipe.objects.get(author=self.other_user)

        original_steps = list(
            self.public_recipe.steps.order_by("step_number")
        )
        forked_steps = list(
            forked_recipe.steps.order_by("step_number")
        )

        self.assertEqual(len(forked_steps), 2)

        for original, copied in zip(original_steps, forked_steps):
            self.assertEqual(copied.step_number, original.step_number)
            self.assertEqual(copied.instruction, original.instruction)
            self.assertNotEqual(copied.pk, original.pk)

    def test_changes_to_fork_do_not_change_original_recipe(self):
        self.client.force_login(self.other_user)

        self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        forked_recipe = Recipe.objects.get(author=self.other_user)

        original_ingredient = self.public_recipe.recipe_ingredients.get(
            ingredient=self.chicken
        )
        copied_ingredient = forked_recipe.recipe_ingredients.get(
            ingredient=self.chicken
        )

        original_step = self.public_recipe.steps.get(step_number=1)
        copied_step = forked_recipe.steps.get(step_number=1)

        copied_ingredient.quantity = 750
        copied_ingredient.save()

        copied_step.instruction = "Modified fork instruction."
        copied_step.save()

        forked_recipe.title = "My Modified Chicken Curry"
        forked_recipe.save()

        original_ingredient.refresh_from_db()
        original_step.refresh_from_db()
        self.public_recipe.refresh_from_db()

        self.assertEqual(original_ingredient.quantity, 500)
        self.assertEqual(
            original_step.instruction,
            "Heat oil in a cooking pot.",
        )
        self.assertEqual(
            self.public_recipe.title,
            "Public Chicken Curry",
        )

    def test_fork_does_not_change_original_ingredient_or_step_counts(self):
        self.client.force_login(self.other_user)

        original_ingredient_count = (
            self.public_recipe.recipe_ingredients.count()
        )
        original_step_count = self.public_recipe.steps.count()

        self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        self.assertEqual(
            self.public_recipe.recipe_ingredients.count(),
            original_ingredient_count,
        )
        self.assertEqual(
            self.public_recipe.steps.count(),
            original_step_count,
        )

    def test_fork_endpoint_requires_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.other_user)

        response = csrf_client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Recipe.objects.count(), 2)

    def test_forked_recipe_detail_shows_original_recipe_link(self):
        self.client.force_login(self.other_user)

        self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        forked_recipe = Recipe.objects.get(author=self.other_user)

        response = self.client.get(
            reverse("recipes:detail", args=[forked_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Forked from:")
        self.assertContains(response, "Public Chicken Curry")

    def test_forked_recipe_is_not_publicly_accessible(self):
        self.client.force_login(self.other_user)

        self.client.post(
            reverse("recipes:fork", args=[self.public_recipe.pk])
        )

        forked_recipe = Recipe.objects.get(author=self.other_user)
        self.client.logout()

        response = self.client.get(
            reverse("recipes:detail", args=[forked_recipe.pk])
        )

        self.assertEqual(response.status_code, 404)
