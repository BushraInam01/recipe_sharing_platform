from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from .models import Recipe, SavedRecipe


class SavedRecipeTests(TestCase):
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

    def test_anonymous_user_cannot_save_recipe(self):
        response = self.client.post(
            reverse("recipes:save", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
        self.assertFalse(SavedRecipe.objects.exists())

    def test_get_request_cannot_save_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("recipes:save", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 405)
        self.assertFalse(SavedRecipe.objects.exists())

    def test_authenticated_user_can_save_public_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:save", args=[self.public_recipe.pk])
        )

        self.assertRedirects(
            response,
            reverse("recipes:detail", args=[self.public_recipe.pk]),
            fetch_redirect_response=False,
        )

        self.assertTrue(
            SavedRecipe.objects.filter(
                user=self.other_user,
                recipe=self.public_recipe,
            ).exists()
        )

    def test_owner_can_save_their_own_private_recipe(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("recipes:save", args=[self.private_recipe.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            SavedRecipe.objects.filter(
                user=self.owner,
                recipe=self.private_recipe,
            ).exists()
        )

    def test_other_user_cannot_save_private_recipe(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:save", args=[self.private_recipe.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(SavedRecipe.objects.exists())

    def test_duplicate_save_does_not_create_duplicate_records(self):
        self.client.force_login(self.other_user)

        save_url = reverse(
            "recipes:save",
            args=[self.public_recipe.pk],
        )

        first_response = self.client.post(save_url)
        second_response = self.client.post(save_url)

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)

        self.assertEqual(
            SavedRecipe.objects.filter(
                user=self.other_user,
                recipe=self.public_recipe,
            ).count(),
            1,
        )

    def test_detail_page_shows_save_button_before_saving(self):
        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("recipes:detail", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Save Recipe")
        self.assertIsNone(response.context["saved_recipe"])

    def test_detail_page_shows_unsave_button_after_saving(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.other_user,
            recipe=self.public_recipe,
        )

        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("recipes:detail", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Remove from Saved Recipes")
        self.assertEqual(response.context["saved_recipe"], saved_recipe)

    def test_anonymous_user_cannot_access_saved_recipes(self):
        response = self.client.get(reverse("recipes:saved"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_user_sees_only_their_own_saved_recipes(self):
        other_users_private_recipe = self.create_recipe(
            author=self.other_user,
            title="Other Users Private Recipe",
            visibility=Recipe.Visibility.PRIVATE,
        )

        SavedRecipe.objects.create(
            user=self.owner,
            recipe=self.public_recipe,
        )

        SavedRecipe.objects.create(
            user=self.other_user,
            recipe=other_users_private_recipe,
        )

        self.client.force_login(self.other_user)

        response = self.client.get(reverse("recipes:saved"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Other Users Private Recipe")
        self.assertNotContains(response, "Public Chicken Curry")

    def test_saved_list_does_not_expose_another_users_private_recipe(self):
        SavedRecipe.objects.create(
            user=self.owner,
            recipe=self.private_recipe,
        )

        self.client.force_login(self.other_user)

        response = self.client.get(reverse("recipes:saved"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Private Family Recipe")

    def test_user_can_unsave_their_own_recipe(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.other_user,
            recipe=self.public_recipe,
        )

        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:unsave", args=[saved_recipe.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            SavedRecipe.objects.filter(pk=saved_recipe.pk).exists()
        )

    def test_user_cannot_unsave_another_users_saved_recipe(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.owner,
            recipe=self.public_recipe,
        )

        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:unsave", args=[saved_recipe.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            SavedRecipe.objects.filter(pk=saved_recipe.pk).exists()
        )

    def test_get_request_cannot_unsave_recipe(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.other_user,
            recipe=self.public_recipe,
        )

        self.client.force_login(self.other_user)

        response = self.client.get(
            reverse("recipes:unsave", args=[saved_recipe.pk])
        )

        self.assertEqual(response.status_code, 405)
        self.assertTrue(
            SavedRecipe.objects.filter(pk=saved_recipe.pk).exists()
        )

    def test_csrf_protection_blocks_save_without_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.other_user)

        response = csrf_client.post(
            reverse("recipes:save", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(SavedRecipe.objects.exists())

    def test_user_can_unsave_private_recipe_they_own(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.owner,
            recipe=self.private_recipe,
        )

        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("recipes:unsave", args=[saved_recipe.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            SavedRecipe.objects.filter(pk=saved_recipe.pk).exists()
        )

    def test_deleted_recipe_is_hidden_from_saved_list(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.other_user,
            recipe=self.public_recipe,
        )

        self.public_recipe.deleted_at = timezone.now()
        self.public_recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.other_user)

        response = self.client.get(reverse("recipes:saved"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Public Chicken Curry")
        self.assertNotIn(
            self.public_recipe.pk,
            [
                item.recipe_id
                for item in response.context["saved_recipes"]
            ],
        )
        self.assertTrue(
            SavedRecipe.objects.filter(pk=saved_recipe.pk).exists()
        )

    def test_deleted_recipe_cannot_be_saved_again(self):
        self.public_recipe.deleted_at = timezone.now()
        self.public_recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:save", args=[self.public_recipe.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(SavedRecipe.objects.exists())

    def test_unsaving_deleted_recipe_redirects_to_saved_list(self):
        saved_recipe = SavedRecipe.objects.create(
            user=self.other_user,
            recipe=self.public_recipe,
        )

        self.public_recipe.deleted_at = timezone.now()
        self.public_recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("recipes:unsave", args=[saved_recipe.pk])
        )

        self.assertRedirects(response, reverse("recipes:saved"))
        self.assertFalse(
            SavedRecipe.objects.filter(pk=saved_recipe.pk).exists()
        )