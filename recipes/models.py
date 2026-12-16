from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

from .utils import clean_ingredient_name, normalize_ingredient_name


class Recipe(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        PRIVATE = "private", "Private"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recipes",
    )

    title = models.CharField(max_length=200)
    description = models.TextField()

    ingredients = models.ManyToManyField(
        "Ingredient",
        through="RecipeIngredient",
        related_name="recipes",
    )

    visibility = models.CharField(
        max_length=10,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
    )

    preparation_time = models.PositiveIntegerField(
        validators=[MinValueValidator(0)],
        help_text="Preparation time in minutes.",
    )

    cooking_time = models.PositiveIntegerField(
        validators=[MinValueValidator(0)],
        help_text="Cooking time in minutes.",
    )

    servings = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        default=1,
    )

    parent_recipe = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="forks",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    deleted_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(preparation_time__gte=0),
                name="recipe_preparation_time_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(cooking_time__gte=0),
                name="recipe_cooking_time_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(servings__gte=1),
                name="recipe_servings_positive",
            ),
            models.CheckConstraint(
                condition=Q(parent_recipe__isnull=True) | ~Q(parent_recipe=F("id")),
                name="recipe_cannot_fork_itself",
            ),
        ]

    def __str__(self):
        return self.title


class Ingredient(models.Model):
    name = models.CharField(max_length=150)

    normalized_name = models.CharField(
        max_length=150,
        unique=True,
        editable=False,
    )

    usda_fdc_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text="Optional USDA FoodData Central identifier.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="unique_ingredient_name_case_insensitive",
            ),
        ]

    def save(self, *args, **kwargs):
        self.name = clean_ingredient_name(self.name)
        self.normalized_name = normalize_ingredient_name(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class RecipeIngredient(models.Model):
    class Unit(models.TextChoices):
        GRAM = "g", "Gram (g)"
        KILOGRAM = "kg", "Kilogram (kg)"
        MILLIGRAM = "mg", "Milligram (mg)"
        MILLILITER = "ml", "Milliliter (ml)"
        LITER = "l", "Liter (l)"
        TEASPOON = "tsp", "Teaspoon"
        TABLESPOON = "tbsp", "Tablespoon"
        CUP = "cup", "Cup"
        PIECE = "piece", "Piece"
        PINCH = "pinch", "Pinch"
        CLOVE = "clove", "Clove"
        SLICE = "slice", "Slice"
        CAN = "can", "Can"

    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="recipe_ingredients",
    )

    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="recipe_ingredients",
    )

    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )

    unit = models.CharField(
        max_length=10,
        choices=Unit.choices,
    )

    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="recipe_ingredient_quantity_positive",
            ),
        ]

    def __str__(self):
        return f"{self.quantity} {self.unit} {self.ingredient.name}"


class RecipeStep(models.Model):
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="steps",
    )

    step_number = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )

    instruction = models.TextField()

    class Meta:
        ordering = ["step_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipe", "step_number"],
                name="unique_recipe_step_number",
            ),
            models.CheckConstraint(
                condition=Q(step_number__gte=1),
                name="recipe_step_number_positive",
            ),
        ]

    def __str__(self):
        return f"{self.recipe.title} - Step {self.step_number}"


class SavedRecipe(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_recipes",
    )

    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name="saved_by",
    )

    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-saved_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "recipe"],
                name="unique_user_saved_recipe",
            ),
        ]

    def __str__(self):
        return f"{self.user.email} saved {self.recipe.title}"
