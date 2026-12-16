from recipes.models import Recipe, RecipeIngredient


def add_ingredient_to_recipe(ingredient, author, visibility="public"):
    """Create a recipe containing the ingredient (public by default).

    Ingredients are only shown to users who can see a recipe using them.
    """
    recipe = Recipe.objects.create(
        author=author,
        title=f"Dish with {ingredient.name}",
        description="Test recipe",
        visibility=visibility,
        preparation_time=1,
        cooking_time=1,
    )
    RecipeIngredient.objects.create(
        recipe=recipe,
        ingredient=ingredient,
        quantity=1,
        unit="piece",
    )
    return recipe
