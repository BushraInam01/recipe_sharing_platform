from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from recipes.models import Ingredient, Recipe, RecipeIngredient


class RecipeFullTextSearchTests(TestCase):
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
        self.potato = Ingredient.objects.create(name="Potato")

        self.public_recipe = self.create_recipe(
            author=self.owner,
            title="Chicken Curry",
            description="A delicious homemade curry.",
        )

        self.private_recipe = self.create_recipe(
            author=self.owner,
            title="Private Chicken Dish",
            description="A special homemade dish.",
            visibility=Recipe.Visibility.PRIVATE,
        )

        self.other_private_recipe = self.create_recipe(
            author=self.other_user,
            title="Other User Private Dish",
            description="A secret recipe.",
            visibility=Recipe.Visibility.PRIVATE,
        )

        self.ingredient_only_recipe = self.create_recipe(
            author=self.owner,
            title="Special Dinner",
            description="A delicious homemade dinner.",
        )

        self.description_recipe = self.create_recipe(
            author=self.owner,
            title="Comforting Meal",
            description="A comforting chicken meal.",
        )

        self.title_recipe = self.create_recipe(
            author=self.owner,
            title="Chicken Feast",
            description="A simple homemade meal.",
        )

        self.add_ingredient(self.public_recipe, self.chicken)
        self.add_ingredient(self.public_recipe, self.onion)

        self.add_ingredient(self.private_recipe, self.chicken)
        self.add_ingredient(self.other_private_recipe, self.chicken)

        self.add_ingredient(self.ingredient_only_recipe, self.chicken)
        self.add_ingredient(self.description_recipe, self.onion)
        self.add_ingredient(self.title_recipe, self.potato)

    def create_recipe(
        self,
        author,
        title,
        description,
        visibility=Recipe.Visibility.PUBLIC,
    ):
        return Recipe.objects.create(
            author=author,
            title=title,
            description=description,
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

    def search(self, query):
        return self.client.get(
            reverse("search:recipe-full-text-search"),
            {"query": query},
        )

    def test_full_text_search_page_loads(self):
        response = self.client.get(
            reverse("search:recipe-full-text-search")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Search Recipes")

    def test_search_matches_recipe_title(self):
        response = self.search("chicken")

        self.assertContains(response, "Chicken Curry")

    def test_search_matches_recipe_description(self):
        response = self.search("comforting")

        self.assertContains(response, "Comforting Meal")

    def test_search_matches_ingredient_name(self):
        response = self.search("chicken")

        self.assertContains(response, "Special Dinner")

    def test_title_matches_rank_above_description_matches(self):
        response = self.search("chicken")

        results = list(response.context["results"])
        result_ids = [recipe.pk for recipe in results]

        self.assertLess(
            result_ids.index(self.title_recipe.pk),
            result_ids.index(self.description_recipe.pk),
        )

    def test_anonymous_user_only_sees_public_recipes(self):
        response = self.search("chicken")

        self.assertContains(response, "Chicken Curry")
        self.assertNotContains(response, "Private Chicken Dish")
        self.assertNotContains(response, "Other User Private Dish")

    def test_owner_can_search_own_private_recipes(self):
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

    def test_unknown_search_term_returns_no_results(self):
        response = self.search("dragonfruitxyz")

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "No matching recipes found.",
        )

    def test_empty_search_shows_validation_error(self):
        response = self.search("")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")

    def test_search_results_do_not_contain_duplicate_recipes(self):
        response = self.search("chicken")

        recipe_ids = [
            recipe.pk
            for recipe in response.context["results"]
        ]

        self.assertEqual(
            len(recipe_ids),
            len(set(recipe_ids)),
        )
