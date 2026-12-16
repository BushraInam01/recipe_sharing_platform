from django.contrib import admin

from .models import MealPlanEntry, WeeklyMealPlan


class MealPlanEntryInline(admin.TabularInline):
    model = MealPlanEntry
    extra = 0
    fields = [
        "recipe",
        "meal_date",
        "meal_type",
        "servings",
    ]
    autocomplete_fields = ["recipe"]


@admin.register(WeeklyMealPlan)
class WeeklyMealPlanAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "week_start_date",
        "created_at",
    ]
    list_filter = ["week_start_date"]
    search_fields = [
        "user__email",
        "user__full_name",
    ]
    ordering = ["-week_start_date"]
    readonly_fields = ["created_at"]
    inlines = [MealPlanEntryInline]


@admin.register(MealPlanEntry)
class MealPlanEntryAdmin(admin.ModelAdmin):
    list_display = [
        "recipe",
        "meal_plan",
        "meal_date",
        "meal_type",
        "servings",
    ]
    list_filter = [
        "meal_type",
        "meal_date",
    ]
    search_fields = [
        "recipe__title",
        "meal_plan__user__email",
    ]
    autocomplete_fields = [
        "recipe",
        "meal_plan",
    ]
