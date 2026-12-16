from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Q

from .models import MealPlanEntry

MASS_CONVERSIONS = {
    "mg": (Decimal("0.001"), "g"),
    "g": (Decimal(1), "g"),
    "kg": (Decimal(1000), "g"),
}

VOLUME_CONVERSIONS = {
    "ml": (Decimal(1), "ml"),
    "l": (Decimal(1000), "ml"),
    "tsp": (Decimal(5), "ml"),
    "tbsp": (Decimal(15), "ml"),
    "cup": (Decimal(240), "ml"),
}

QUANTITY_PRECISION = Decimal("0.001")


def build_shopping_list(meal_plan):
    """
    Build a shopping list from recipes visible to the meal-plan owner.

    Ingredient quantities are scaled according to planned servings.
    Compatible mass and volume units are converted and combined.
    Count-based units remain separate.
    Private recipes belonging to other users are excluded.
    """

    totals = defaultdict(Decimal)
    ingredient_details = {}

    entries = (
        MealPlanEntry.objects.filter(meal_plan=meal_plan)
        .filter(Q(recipe__visibility="public") | Q(recipe__author_id=meal_plan.user_id))
        .select_related("recipe")
        .prefetch_related("recipe__recipe_ingredients__ingredient")
    )

    for entry in entries:
        recipe = entry.recipe

        serving_multiplier = Decimal(entry.servings) / Decimal(recipe.servings)

        for recipe_ingredient in recipe.recipe_ingredients.all():
            ingredient = recipe_ingredient.ingredient
            original_unit = recipe_ingredient.unit

            quantity = recipe_ingredient.quantity * serving_multiplier

            if original_unit in MASS_CONVERSIONS:
                factor, display_unit = MASS_CONVERSIONS[original_unit]
                quantity *= factor

            elif original_unit in VOLUME_CONVERSIONS:
                factor, display_unit = VOLUME_CONVERSIONS[original_unit]
                quantity *= factor

            else:
                display_unit = original_unit

            notes = recipe_ingredient.notes.strip()

            group_key = (
                ingredient.normalized_name,
                display_unit,
                notes.casefold(),
            )

            totals[group_key] += quantity

            if group_key not in ingredient_details:
                ingredient_details[group_key] = {
                    "ingredient": ingredient.name,
                    "unit": display_unit,
                    "notes": notes,
                }

    shopping_items = []

    for group_key, total_quantity in totals.items():
        details = ingredient_details[group_key]

        shopping_items.append(
            {
                "ingredient": details["ingredient"],
                "quantity": total_quantity.quantize(
                    QUANTITY_PRECISION,
                    rounding=ROUND_HALF_UP,
                ),
                "unit": details["unit"],
                "notes": details["notes"],
            }
        )

    shopping_items.sort(
        key=lambda item: (
            item["ingredient"].casefold(),
            item["unit"],
            item["notes"].casefold(),
        )
    )

    return shopping_items
