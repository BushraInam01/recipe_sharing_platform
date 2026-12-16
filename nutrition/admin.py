from django.contrib import admin

from .models import NutritionRecord


@admin.register(NutritionRecord)
class NutritionRecordAdmin(admin.ModelAdmin):
    list_display = (
        "ingredient",
        "source",
        "source_food_id",
        "calories_per_100g",
        "protein_per_100g",
        "carbohydrates_per_100g",
        "fat_per_100g",
        "fetched_at",
    )

    search_fields = (
        "ingredient__name",
        "source",
        "source_food_id",
    )

    list_filter = ("source",)

    readonly_fields = ("fetched_at",)
