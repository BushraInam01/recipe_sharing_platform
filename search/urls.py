from django.urls import path

from .views import ingredient_search, recipe_full_text_search

app_name = "search"

urlpatterns = [
    path("", ingredient_search, name="ingredient-search"),
    path("recipes/", recipe_full_text_search, name="recipe-full-text-search"),
]
