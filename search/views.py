import re

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.core.paginator import Paginator
from django.db.models import Q, StringAgg, Value
from django.shortcuts import render

from recipes.models import Recipe

from .forms import IngredientSearchForm, RecipeFullTextSearchForm

RESULTS_PER_PAGE = 12


def get_visible_recipes(user):
    visibility_filter = Q(visibility=Recipe.Visibility.PUBLIC)

    if user.is_authenticated:
        visibility_filter |= Q(author=user)

    return Recipe.objects.filter(
        visibility_filter,
        deleted_at__isnull=True,
    )


def normalize_ingredient_name(value):
    """Normalize common English plural forms for ingredient matching."""
    words = value.casefold().strip().split()
    normalized_words = []

    for word in words:
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 4 and word.endswith("oes"):
            word = word[:-2]
        elif (
            len(word) > 3
            and word.endswith("s")
            and not word.endswith(("ss", "us", "is"))
        ):
            word = word[:-1]

        normalized_words.append(word)

    return " ".join(normalized_words)


def ingredient_q(term):
    word = normalize_ingredient_name(term)

    if word.endswith("y"):
        pattern = re.escape(word[:-1]) + "(y|ys|ies)"
    else:
        pattern = re.escape(word) + "(s|es)?"

    return Q(
        recipe_ingredients__ingredient__normalized_name__iregex=(rf"\m{pattern}\M")
    )


def paginate_results(request, queryset):
    paginator = Paginator(queryset, RESULTS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    return {
        "results": page_obj.object_list,
        "page_obj": page_obj,
        "total_results": paginator.count,
        "pagination_query": query_params.urlencode(),
    }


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
                ingredient_filter |= ingredient_q(ingredient)

            queryset = queryset.filter(ingredient_filter)
        else:
            for ingredient in ingredients:
                queryset = queryset.filter(ingredient_q(ingredient))

        results = (
            queryset.distinct()
            .select_related("author")
            .prefetch_related(
                "recipe_ingredients__ingredient",
                "steps",
            )
        )

    context = {
        "form": form,
        "results": results,
        "page_obj": None,
        "total_results": 0,
        "pagination_query": "",
    }

    if form.is_valid():
        context.update(paginate_results(request, results))

    return render(request, "search/ingredient_search.html", context)


def recipe_full_text_search(request):
    results = Recipe.objects.none()
    form = RecipeFullTextSearchForm(request.GET or None)

    if form.is_valid():
        search_term = form.cleaned_data["query"]

        ingredient_text = StringAgg(
            "recipe_ingredients__ingredient__name",
            delimiter=Value(" "),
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
            queryset.annotate(search_document=search_vector)
            .annotate(search_rank=SearchRank(search_vector, search_query))
            .filter(search_document=search_query)
            .order_by("-search_rank", "title", "pk")
            .select_related("author")
            .prefetch_related(
                "recipe_ingredients__ingredient",
                "steps",
            )
        )

    context = {
        "form": form,
        "results": results,
        "page_obj": None,
        "total_results": 0,
        "pagination_query": "",
    }

    if form.is_valid():
        context.update(paginate_results(request, results))

    return render(
        request,
        "search/recipe_full_text_search.html",
        context,
    )
