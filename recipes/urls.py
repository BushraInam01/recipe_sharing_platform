from django.urls import path

from .views import (
    ForkRecipeView,
    MyRecipesView,
    RecipeCreateView,
    RecipeDeleteView,
    RecipeDetailView,
    RecipeListView,
    RecipeUpdateView,
    SavedRecipesView,
    SaveRecipeView,
    UnsaveRecipeView,
)

app_name = "recipes"

urlpatterns = [
    path("", RecipeListView.as_view(), name="list"),
    path("create/", RecipeCreateView.as_view(), name="create"),
    path("my-recipes/", MyRecipesView.as_view(), name="my-recipes"),
    path("saved/", SavedRecipesView.as_view(), name="saved"),
    path("<int:pk>/save/", SaveRecipeView.as_view(), name="save"),
    path("<int:pk>/unsave/", UnsaveRecipeView.as_view(), name="unsave"),
    path("<int:pk>/fork/", ForkRecipeView.as_view(), name="fork"),
    path("<int:pk>/edit/", RecipeUpdateView.as_view(), name="edit"),
    path("<int:pk>/delete/", RecipeDeleteView.as_view(), name="delete"),
    path("<int:pk>/", RecipeDetailView.as_view(), name="detail"),
]
