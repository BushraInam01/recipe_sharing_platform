from datetime import timedelta

from django import forms
from django.db.models import Q

from recipes.models import Recipe
from .models import MealPlanEntry, WeeklyMealPlan


class RecipeSelect(forms.Select):
    def __init__(self, *args, recipe_servings=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.recipe_servings = recipe_servings or {}

    def create_option(
        self,
        name,
        value,
        label,
        selected,
        index,
        subindex=None,
        attrs=None,
    ):
        option = super().create_option(
            name,
            value,
            label,
            selected,
            index,
            subindex=subindex,
            attrs=attrs,
        )

        recipe_id = str(value) if value else None

        if recipe_id in self.recipe_servings:
            option["attrs"]["data-servings"] = (
                self.recipe_servings[recipe_id]
            )

        return option


class WeeklyMealPlanForm(forms.ModelForm):
    class Meta:
        model = WeeklyMealPlan
        fields = ["week_start_date"]
        widgets = {
            "week_start_date": forms.DateInput(
                attrs={"type": "date"},
                format="%Y-%m-%d",
            ),
        }

    def clean_week_start_date(self):
        week_start_date = self.cleaned_data["week_start_date"]

        if week_start_date.weekday() != 0:
            raise forms.ValidationError(
                "Please select a Monday as the week start date."
            )

        return week_start_date


class MealPlanEntryForm(forms.ModelForm):
    class Meta:
        model = MealPlanEntry
        fields = [
            "recipe",
            "meal_date",
            "meal_type",
            "servings",
        ]
        widgets = {
            "meal_date": forms.DateInput(
                attrs={"type": "date"},
                format="%Y-%m-%d",
            ),
        }

    def __init__(self, *args, user, meal_plan, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user
        self.meal_plan = meal_plan

        recipe_queryset = Recipe.objects.filter(
            deleted_at__isnull=True,
        ).filter(
            Q(visibility=Recipe.Visibility.PUBLIC)
            | Q(author=user)
        ).distinct().order_by("title")

        self.fields["recipe"].queryset = recipe_queryset

        recipe_servings = {
            str(recipe.pk): recipe.servings
            for recipe in recipe_queryset
        }

        recipe_widget = RecipeSelect(
            recipe_servings=recipe_servings,
        )

        self.fields["recipe"].widget = recipe_widget

        self.fields["recipe"].widget.choices = (
            self.fields["recipe"].choices
        )

        if not self.is_bound:
            selected_recipe = self.initial.get("recipe")

            if selected_recipe is None and self.instance.pk:
                selected_recipe = self.instance.recipe

            if selected_recipe:
                if isinstance(selected_recipe, Recipe):
                    selected_recipe = selected_recipe.pk

                if str(selected_recipe) in recipe_servings:
                    self.initial["servings"] = recipe_servings[
                        str(selected_recipe)
                    ]

    def clean_meal_date(self):
        meal_date = self.cleaned_data["meal_date"]

        week_start = self.meal_plan.week_start_date
        week_end = week_start + timedelta(days=6)

        if not week_start <= meal_date <= week_end:
            raise forms.ValidationError(
                "Select a date within the chosen meal-planning week."
            )

        return meal_date

    def clean_servings(self):
        servings = self.cleaned_data["servings"]

        if servings < 1:
            raise forms.ValidationError(
                "Servings must be at least 1."
            )

        return servings

    def clean(self):
        cleaned_data = super().clean()
        recipe = cleaned_data.get("recipe")

        if recipe and (
            recipe.deleted_at is not None
            or not (
                recipe.visibility == Recipe.Visibility.PUBLIC
                or recipe.author_id == self.user.pk
            )
        ):
            self.add_error(
                "recipe",
                "You cannot add this recipe to your meal plan.",
            )

        return cleaned_data