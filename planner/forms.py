from django import forms
from django.db.models import Q

from recipes.models import Recipe
from .models import MealPlanEntry, WeeklyMealPlan
from datetime import timedelta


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

        self.fields["recipe"].queryset = Recipe.objects.filter(
            Q(visibility=Recipe.Visibility.PUBLIC)
            | Q(author=user)
        ).distinct().order_by("title")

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

        if recipe and not (
            recipe.visibility == Recipe.Visibility.PUBLIC
            or recipe.author_id == self.user.pk
        ):
            self.add_error(
                "recipe",
                "You cannot add this recipe to your meal plan.",
            )

        return cleaned_data
