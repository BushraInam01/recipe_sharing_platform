from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from recipes.models import Ingredient, Recipe, RecipeIngredient, SavedRecipe


class PaginationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = CustomUser.objects.create_user(
            email="pager@example.com",
            password="StrongPassword123!",
            full_name="Pager",
        )
        cls.egg = Ingredient.objects.create(name="Egg")
        cls.recipes = []
        for number in range(30):
            recipe = Recipe.objects.create(
                author=cls.user,
                title=f"Egg dish {number:02d}",
                description="Tasty egg recipe",
                preparation_time=1,
                cooking_time=1,
            )
            RecipeIngredient.objects.create(
                recipe=recipe, ingredient=cls.egg, quantity=1, unit="piece"
            )
            cls.recipes.append(recipe)

    def test_explore_shows_twelve_per_page(self):
        response = self.client.get(reverse("recipes:list"))

        self.assertEqual(len(response.context["recipes"]), 12)
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 3)
        self.assertContains(response, "Page 1 of 3")

    def test_last_page_has_remaining_recipes(self):
        response = self.client.get(reverse("recipes:list"), {"page": 3})

        self.assertEqual(len(response.context["recipes"]), 6)

    def test_invalid_page_does_not_crash(self):
        response = self.client.get(reverse("recipes:list"), {"page": "abc"})
        self.assertEqual(response.status_code, 200)

    def test_my_recipes_and_saved_are_paginated(self):
        self.client.force_login(self.user)
        for recipe in self.recipes[:15]:
            SavedRecipe.objects.create(user=self.user, recipe=recipe)

        mine = self.client.get(reverse("recipes:my-recipes"))
        saved = self.client.get(reverse("recipes:saved"))

        self.assertEqual(len(mine.context["recipes"]), 12)
        self.assertEqual(len(saved.context["saved_recipes"]), 12)

    def test_ingredient_search_paginates_and_keeps_query_in_links(self):
        response = self.client.get(
            reverse("search:ingredient-search"),
            {"ingredients": "egg", "match_mode": "any"},
        )

        self.assertEqual(len(response.context["results"]), 12)
        self.assertContains(response, "Found 30 matching recipe(s).")
        self.assertContains(response, "ingredients=egg")
        self.assertContains(response, "page=2")

        second = self.client.get(
            reverse("search:ingredient-search"),
            {"ingredients": "egg", "match_mode": "any", "page": 3},
        )
        self.assertEqual(len(second.context["results"]), 6)

    def test_full_text_search_paginates(self):
        response = self.client.get(
            reverse("search:recipe-full-text-search"), {"query": "egg"}
        )

        self.assertEqual(len(response.context["results"]), 12)
        self.assertContains(response, "Found 30 matching recipe(s).")
