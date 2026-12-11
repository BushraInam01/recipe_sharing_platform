from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class NutritionRecord(models.Model):
    ingredient = models.OneToOneField(
        "recipes.Ingredient",
        on_delete=models.CASCADE,
        related_name="nutrition_record",
    )

    source = models.CharField(
        max_length=50,
        default="USDA FoodData Central",
    )

    source_food_id = models.PositiveBigIntegerField()

    calories_per_100g = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    protein_per_100g = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    carbohydrates_per_100g = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    fat_per_100g = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    fetched_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-fetched_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(calories_per_100g__isnull=True)
                | Q(calories_per_100g__gte=0),
                name="nutrition_calories_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(protein_per_100g__isnull=True)
                | Q(protein_per_100g__gte=0),
                name="nutrition_protein_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(carbohydrates_per_100g__isnull=True)
                | Q(carbohydrates_per_100g__gte=0),
                name="nutrition_carbs_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(fat_per_100g__isnull=True)
                | Q(fat_per_100g__gte=0),
                name="nutrition_fat_nonnegative",
            ),
        ]

    def __str__(self):
        return f"Nutrition data for {self.ingredient.name}"
