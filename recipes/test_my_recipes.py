from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from .models import Recipe


class MyRecipesViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="owner@example.com",
            full_name="Recipe Owner",
            password="StrongPassword@123",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other@example.com",
            full_name="Other User",
            password="StrongPassword@123",
        )

        self.url = reverse("recipes:my-recipes")

    def create_recipe(self, author, title, visibility):
        return Recipe.objects.create(
            author=author,
            title=title,
            description=f"{title} description.",
            visibility=visibility,
            preparation_time=10,
            cooking_time=20,
            servings=2,
        )

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={self.url}",
        )

    def test_authenticated_user_can_open_my_recipes_page(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "recipes/my_recipes.html")

    def test_user_sees_only_their_own_recipes(self):
        own_recipe = self.create_recipe(
            self.user,
            "My Chicken Curry",
            Recipe.Visibility.PUBLIC,
        )

        self.create_recipe(
            self.other_user,
            "Other User's Soup",
            Recipe.Visibility.PUBLIC,
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            list(response.context["recipes"]),
            [own_recipe],
        )

    def test_user_can_see_their_own_private_recipes(self):
        private_recipe = self.create_recipe(
            self.user,
            "My Private Recipe",
            Recipe.Visibility.PRIVATE,
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertContains(response, "My Private Recipe")
        self.assertEqual(
            list(response.context["recipes"]),
            [private_recipe],
        )

    def test_empty_recipe_list_is_displayed(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "You haven't created any recipes yet.",
        )
        self.assertQuerySetEqual(
            response.context["recipes"],
            [],
        )

    def test_other_users_private_recipes_are_not_exposed(self):
        self.create_recipe(
            self.other_user,
            "Secret Private Recipe",
            Recipe.Visibility.PRIVATE,
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertNotContains(response, "Secret Private Recipe")
        self.assertEqual(
            response.context["recipes"].count(),
            0,
        )

    def test_deleted_recipe_is_hidden_from_my_recipes(self):
        deleted_recipe = self.create_recipe(
            self.user,
            "Deleted Chicken Curry",
            Recipe.Visibility.PUBLIC,
        )
        deleted_recipe.deleted_at = timezone.now()
        deleted_recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        recipe_ids = [
            recipe.pk
            for recipe in response.context["recipes"]
        ]

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(deleted_recipe.pk, recipe_ids)
        self.assertNotContains(response, "Deleted Chicken Curry")