from django.contrib.postgres.aggregates import StringAgg
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import Q
from django.shortcuts import render

from recipes.models import Recipe
from .forms import IngredientSearchForm, RecipeFullTextSearchForm


def get_visible_recipes(user):
    visibility_filter = Q(
        visibility=Recipe.Visibility.PUBLIC
    )

    if user.is_authenticated:
        visibility_filter |= Q(author=user)

    return Recipe.objects.filter(visibility_filter)


def ingredient_search(request):
    results = Recipe.objects.none()
    form = IngredientSearchForm(request.GET or None)

    if form.is_valid():
        ingredients = form.cleaned_data["ingredients"]
        match_mode = form.cleaned_data["match_mode"]

        queryset = get_visible_recipes(request.user)

        if match_mode == "any":
            ingredient_filter = Q()

            for ingredient in ingredients:
                ingredient_filter |= Q(
                    recipe_ingredients__ingredient__name__icontains=ingredient
                )

            queryset = queryset.filter(ingredient_filter)

        else:
            for ingredient in ingredients:
                queryset = queryset.filter(
                    recipe_ingredients__ingredient__name__icontains=ingredient
                )

        results = (
            queryset.distinct()
            .select_related("author")
            .prefetch_related(
                "recipe_ingredients__ingredient",
                "steps",
            )
        )

    return render(
        request,
        "search/ingredient_search.html",
        {
            "form": form,
            "results": results,
        },
    )


def recipe_full_text_search(request):
    results = Recipe.objects.none()
    form = RecipeFullTextSearchForm(request.GET or None)

    if form.is_valid():
        search_term = form.cleaned_data["query"]

        ingredient_text = StringAgg(
            "recipe_ingredients__ingredient__name",
            delimiter=" ",
            distinct=True,
        )

        search_vector = (
            SearchVector("title", weight="A", config="english")
            + SearchVector("description", weight="B", config="english")
            + SearchVector(
                ingredient_text,
                weight="C",
                config="english",
            )
        )

        search_query = SearchQuery(
            search_term,
            config="english",
            search_type="websearch",
        )

        queryset = get_visible_recipes(request.user)

        results = (
            queryset
            .annotate(search_document=search_vector)
            .annotate(
                search_rank=SearchRank(
                    search_vector,
                    search_query,
                )
            )
            .filter(search_document=search_query)
            .order_by("-search_rank", "title", "pk")
            .select_related("author")
            .prefetch_related(
                "recipe_ingredients__ingredient",
                "steps",
            )
        )

    return render(
        request,
        "search/recipe_full_text_search.html",
        {
            "form": form,
            "results": results,
        },
    )
