from django.db.models import Q

from .models import Ingredient, Recipe


def get_visible_recipes(user=None):
    """Recipes the user may see: public ones, plus their own (not deleted)."""
    visibility_filter = Q(visibility=Recipe.Visibility.PUBLIC)

    if user is not None and user.is_authenticated:
        visibility_filter |= Q(author=user)

    return Recipe.objects.filter(visibility_filter, deleted_at__isnull=True)


def get_visible_ingredients(user=None):
    """Ingredients used by recipes the user is allowed to see.

    Ingredients that only appear in other people's private recipes are
    left out so their names cannot leak.
    """
    return Ingredient.objects.filter(
        recipe_ingredients__recipe__in=get_visible_recipes(user)
    ).distinct()
