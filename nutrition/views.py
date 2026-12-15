from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse

from .forms import NutritionSearchForm
from .models import NutritionRecord
from .services import (
    USDAAPIError,
    cache_nutrition_record,
    fetch_usda_food_details,
    search_usda_foods,
)


USDA_RATE_LIMIT = 20  # allowed USDA lookups per user
USDA_RATE_WINDOW = 60  # seconds


def usda_rate_limit_exceeded(user):
    """Return True when the user made too many USDA lookups recently."""
    key = f"usda-lookups:{user.pk}"
    cache.add(key, 0, USDA_RATE_WINDOW)

    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, USDA_RATE_WINDOW)
        count = 1

    return count > USDA_RATE_LIMIT


RATE_LIMIT_MESSAGE = (
    "Too many nutrition lookups. Please wait a minute and try again."
)


@login_required
def nutrition_calculator(request):
    form = NutritionSearchForm(request.GET or None)
    nutrition_record = None
    food_results = []
    selected_ingredient = None

    if request.method == "GET" and request.GET:
        if form.is_valid():
            selected_ingredient = form.cleaned_data["ingredient"]

            nutrition_record = NutritionRecord.objects.filter(
                ingredient=selected_ingredient
            ).first()

            nutrients_incomplete = (
                nutrition_record is None
                or any(
                    value is None
                    for value in (
                        nutrition_record.calories_per_100g,
                        nutrition_record.protein_per_100g,
                        nutrition_record.carbohydrates_per_100g,
                        nutrition_record.fat_per_100g,
                    )
                )
            )

            if nutrients_incomplete:
                if usda_rate_limit_exceeded(request.user):
                    messages.error(request, RATE_LIMIT_MESSAGE)
                else:
                    try:
                        food_results = search_usda_foods(
                            selected_ingredient.name
                        )
                    except USDAAPIError as error:
                        messages.error(request, str(error))

                if nutrition_record is not None:
                    messages.warning(
                        request,
                        "Some nutrition values are unavailable. "
                        "You can select another USDA food result.",
                    )

    if request.method == "POST":
        ingredient_id = request.POST.get("ingredient_id")
        fdc_id = request.POST.get("fdc_id")

        selection_form = NutritionSearchForm(
            {"ingredient": ingredient_id}
        )

        if not selection_form.is_valid():
            messages.error(
                request,
                "Please select a valid ingredient.",
            )
            return redirect("nutrition:calculator")

        selected_ingredient = selection_form.cleaned_data["ingredient"]
        calculator_url = (
            f"{reverse('nutrition:calculator')}?ingredient="
            f"{selected_ingredient.pk}"
        )

        if usda_rate_limit_exceeded(request.user):
            messages.error(request, RATE_LIMIT_MESSAGE)
            return redirect(calculator_url)

        try:
            fdc_id = int(fdc_id)

            if fdc_id <= 0:
                raise ValueError("Invalid USDA Food ID.")

            matching_foods = search_usda_foods(
                selected_ingredient.name
            )

            if not any(
                food["fdc_id"] == fdc_id
                for food in matching_foods
            ):
                raise ValueError(
                    "Selected food does not match search results."
                )

            food_data = fetch_usda_food_details(fdc_id)

            if food_data.get("fdcId") != fdc_id:
                raise ValueError(
                    "USDA returned a different Food ID."
                )

            cache_nutrition_record(
                selected_ingredient,
                food_data,
            )

            messages.success(
                request,
                "Nutrition information has been saved successfully.",
            )

        except (TypeError, ValueError, USDAAPIError):
            messages.error(
                request,
                "Unable to retrieve valid nutrition information. "
                "Please try again.",
            )

        return redirect(calculator_url)

    return render(
        request,
        "nutrition/calculator.html",
        {
            "form": form,
            "nutrition_record": nutrition_record,
            "food_results": food_results,
            "selected_ingredient": selected_ingredient,
        },
    )
