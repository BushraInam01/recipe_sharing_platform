from django.contrib import admin

from .models import (
    Ingredient,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    SavedRecipe,
)


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 1
    autocomplete_fields = ("ingredient",)


class RecipeStepInline(admin.TabularInline):
    model = RecipeStep
    extra = 1
    ordering = ("step_number",)


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "author",
        "visibility",
        "preparation_time",
        "cooking_time",
        "servings",
        "created_at",
    )

    list_filter = (
        "visibility",
        "created_at",
    )

    search_fields = (
        "title",
        "description",
        "author__email",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    autocomplete_fields = (
        "author",
        "parent_recipe",
    )

    inlines = (
        RecipeIngredientInline,
        RecipeStepInline,
    )


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "normalized_name",
        "usda_fdc_id",
        "created_at",
    )

    search_fields = (
        "name",
        "normalized_name",
    )

    readonly_fields = (
        "normalized_name",
        "created_at",
    )

    ordering = ("name",)


@admin.register(RecipeIngredient)
class RecipeIngredientAdmin(admin.ModelAdmin):
    list_display = (
        "recipe",
        "ingredient",
        "quantity",
        "unit",
    )

    list_filter = ("unit",)

    search_fields = (
        "recipe__title",
        "ingredient__name",
    )

    autocomplete_fields = (
        "recipe",
        "ingredient",
    )


@admin.register(RecipeStep)
class RecipeStepAdmin(admin.ModelAdmin):
    list_display = (
        "recipe",
        "step_number",
    )

    search_fields = (
        "recipe__title",
        "instruction",
    )

    autocomplete_fields = ("recipe",)


@admin.register(SavedRecipe)
class SavedRecipeAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "recipe",
        "saved_at",
    )

    search_fields = (
        "user__email",
        "recipe__title",
    )

    readonly_fields = ("saved_at",)

    autocomplete_fields = (
        "user",
        "recipe",
    )
