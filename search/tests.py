from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from recipes.models import Ingredient, Recipe, RecipeIngredient


class IngredientSearchTests(TestCase):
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

        self.chicken = Ingredient.objects.create(name="Chicken")
        self.onion = Ingredient.objects.create(name="Onion")
        self.tomato = Ingredient.objects.create(name="Tomato")
        self.potato = Ingredient.objects.create(name="Potato")
        self.egg = Ingredient.objects.create(name="Egg")
        self.eggplant = Ingredient.objects.create(name="Eggplant")
        self.chicken_breast = Ingredient.objects.create(
            name="Chicken Breast"
        )

        self.public_recipe = self.create_recipe(
            author=self.owner,
            title="Chicken Curry",
            visibility=Recipe.Visibility.PUBLIC,
        )

        self.private_recipe = self.create_recipe(
            author=self.owner,
            title="Private Chicken Dish",
            visibility=Recipe.Visibility.PRIVATE,
        )

        self.other_private_recipe = self.create_recipe(
            author=self.other_user,
            title="Other User Private Dish",
            visibility=Recipe.Visibility.PRIVATE,
        )

        self.egg_recipe = self.create_recipe(
            author=self.owner,
            title="Egg Toast",
            visibility=Recipe.Visibility.PUBLIC,
        )

        self.eggplant_recipe = self.create_recipe(
            author=self.owner,
            title="Eggplant Curry",
            visibility=Recipe.Visibility.PUBLIC,
        )

        self.chicken_breast_recipe = self.create_recipe(
            author=self.owner,
            title="Chicken Breast Roast",
            visibility=Recipe.Visibility.PUBLIC,
        )

        self.add_ingredient(self.public_recipe, self.chicken)
        self.add_ingredient(self.public_recipe, self.onion)
        self.add_ingredient(self.public_recipe, self.tomato)

        self.add_ingredient(self.private_recipe, self.chicken)
        self.add_ingredient(self.private_recipe, self.potato)

        self.add_ingredient(self.other_private_recipe, self.chicken)

        self.add_ingredient(self.egg_recipe, self.egg)
        self.add_ingredient(self.eggplant_recipe, self.eggplant)

        self.add_ingredient(
            self.chicken_breast_recipe,
            self.chicken_breast,
        )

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

    def add_ingredient(self, recipe, ingredient):
        RecipeIngredient.objects.create(
            recipe=recipe,
            ingredient=ingredient,
            quantity=1,
            unit=RecipeIngredient.Unit.PIECE,
        )

    def search(self, ingredients, match_mode="any"):
        return self.client.get(
            reverse("search:ingredient-search"),
            {
                "ingredients": ingredients,
                "match_mode": match_mode,
            },
        )

    def test_search_page_loads(self):
        response = self.client.get(
            reverse("search:ingredient-search")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "What Can I Cook?")

    def test_anonymous_user_can_search_public_recipes(self):
        response = self.search("chicken")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Chicken Curry")
        self.assertNotContains(response, "Private Chicken Dish")
        self.assertNotContains(response, "Other User Private Dish")

    def test_authenticated_user_can_search_own_private_recipes(self):
        self.client.force_login(self.owner)

        response = self.search("chicken")

        self.assertContains(response, "Chicken Curry")
        self.assertContains(response, "Private Chicken Dish")
        self.assertNotContains(response, "Other User Private Dish")

    def test_user_cannot_search_another_users_private_recipes(self):
        self.client.force_login(self.other_user)

        response = self.search("chicken")

        self.assertContains(response, "Chicken Curry")
        self.assertContains(response, "Other User Private Dish")
        self.assertNotContains(response, "Private Chicken Dish")

    def test_any_mode_matches_at_least_one_ingredient(self):
        response = self.search("chicken, potato", "any")

        self.assertContains(response, "Chicken Curry")
        self.assertNotContains(response, "Private Chicken Dish")
        self.assertNotContains(response, "Other User Private Dish")

    def test_all_mode_matches_recipes_containing_every_ingredient(self):
        response = self.search("chicken, onion", "all")

        self.assertContains(response, "Chicken Curry")
        self.assertNotContains(response, "Private Chicken Dish")

    def test_all_mode_does_not_match_recipe_missing_an_ingredient(self):
        response = self.search("chicken, potato", "all")

        self.assertNotContains(response, "Chicken Curry")

    def test_search_is_case_insensitive(self):
        response = self.search("CHICKEN")

        self.assertContains(response, "Chicken Curry")

    def test_search_ignores_duplicate_ingredients(self):
        response = self.search("chicken, chicken")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["results"].filter(
                pk=self.public_recipe.pk
            ).count(),
            1,
        )

    def test_empty_ingredient_search_shows_validation_error(self):
        response = self.search("")

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "This field is required.",
        )

    def test_more_than_twenty_ingredients_are_rejected(self):
        ingredients = ", ".join(
            f"ingredient{i}" for i in range(21)
        )

        response = self.search(ingredients)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "You can search for up to 20 ingredients at a time.",
        )

    def test_unknown_ingredient_returns_no_results(self):
        response = self.search("dragon fruit")

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "No matching recipes found.",
        )

    def test_invalid_match_mode_is_rejected(self):
        response = self.search("chicken", "invalid")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "match_mode",
            response.context["form"].errors,
        )

    def test_search_results_do_not_include_duplicate_recipes(self):
        response = self.search("chicken, onion, tomato")

        recipe_ids = [
            recipe.pk
            for recipe in response.context["results"]
        ]

        self.assertEqual(
            len(recipe_ids),
            len(set(recipe_ids)),
        )

    def test_private_recipe_is_not_leaked_to_anonymous_user(self):
        response = self.search("chicken")

        result_ids = [
            recipe.pk
            for recipe in response.context["results"]
        ]

        self.assertNotIn(self.private_recipe.pk, result_ids)
        self.assertNotIn(self.other_private_recipe.pk, result_ids)

    def test_plural_tomatoes_matches_tomato_ingredient(self):
        response = self.search("tomatoes")

        self.assertContains(response, "Chicken Curry")

    def test_plural_eggs_matches_egg_ingredient(self):
        response = self.search("eggs")

        self.assertContains(response, "Egg Toast")
        self.assertNotContains(response, "Eggplant Curry")

    def test_chicken_matches_chicken_breast_ingredient(self):
        response = self.search("chicken")

        self.assertContains(response, "Chicken Breast Roast")

    def test_egg_does_not_match_eggplant_ingredient(self):
        response = self.search("egg")

        self.assertContains(response, "Egg Toast")
        self.assertNotContains(response, "Eggplant Curry")

    def test_ingredient_search_excludes_deleted_recipe(self):
        self.public_recipe.deleted_at = timezone.now()
        self.public_recipe.save(update_fields=["deleted_at"])

        response = self.search("chicken")

        result_ids = [
            recipe.pk
            for recipe in response.context["results"]
        ]

        self.assertNotIn(self.public_recipe.pk, result_ids)
        self.assertContains(response, "Chicken Breast Roast")


class RecipeFullTextSearchTests(TestCase):
    def setUp(self):
        self.owner = CustomUser.objects.create_user(
            email="fulltext-owner@example.com",
            full_name="Full Text Owner",
            password="StrongPassword@123",
        )

        self.active_recipe = Recipe.objects.create(
            author=self.owner,
            title="Saffron Chicken Special",
            description="A delicious saffron chicken meal.",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=10,
            cooking_time=20,
            servings=2,
        )

        self.deleted_recipe = Recipe.objects.create(
            author=self.owner,
            title="Archived Saffron Chicken",
            description="This saffron recipe is no longer available.",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=10,
            cooking_time=20,
            servings=2,
            deleted_at=timezone.now(),
        )

    def test_full_text_search_finds_active_recipe(self):
        response = self.client.get(
            reverse("search:recipe-full-text-search"),
            {"query": "saffron"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Saffron Chicken Special")

    def test_full_text_search_excludes_deleted_recipe(self):
        response = self.client.get(
            reverse("search:recipe-full-text-search"),
            {"query": "saffron"},
        )

        result_ids = [
            recipe.pk
            for recipe in response.context["results"]
        ]

        self.assertIn(self.active_recipe.pk, result_ids)
        self.assertNotIn(self.deleted_recipe.pk, result_ids)
        self.assertNotContains(response, "Archived Saffron Chicken")