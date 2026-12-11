from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class WeeklyMealPlan(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="weekly_meal_plans",
    )

    week_start_date = models.DateField(
        help_text="Monday date of the planned week.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-week_start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "week_start_date"],
                name="unique_user_weekly_meal_plan",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.week_start_date
            and self.week_start_date.weekday() != 0
        ):
            raise ValidationError({
                "week_start_date": (
                    "The week must start on a Monday."
                )
            })

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"Week of {self.week_start_date}"
        )


class MealPlanEntry(models.Model):
    class MealType(models.TextChoices):
        BREAKFAST = "breakfast", "Breakfast"
        LUNCH = "lunch", "Lunch"
        DINNER = "dinner", "Dinner"

    meal_plan = models.ForeignKey(
        WeeklyMealPlan,
        on_delete=models.CASCADE,
        related_name="entries",
    )

    recipe = models.ForeignKey(
        "recipes.Recipe",
        on_delete=models.PROTECT,
        related_name="meal_plan_entries",
    )

    meal_date = models.DateField()

    meal_type = models.CharField(
        max_length=10,
        choices=MealType.choices,
    )

    servings = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        default=1,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = [
            "meal_date",
            "meal_type",
            "id",
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(servings__gte=1),
                name="meal_plan_entry_servings_positive",
            ),
        ]

    def clean(self):
        super().clean()

        if self.meal_plan_id and self.meal_date:
            week_start = self.meal_plan.week_start_date
            week_end = week_start + timedelta(days=6)

            if not week_start <= self.meal_date <= week_end:
                raise ValidationError({
                    "meal_date": (
                        "Meal date must be within the selected week."
                    )
                })

    def __str__(self):
        return (
            f"{self.recipe.title} - "
            f"{self.meal_date} - {self.get_meal_type_display()}"
        )
