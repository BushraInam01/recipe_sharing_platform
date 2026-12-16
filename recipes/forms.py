from django import forms
from django.forms import inlineformset_factory

from .models import (
    Ingredient,
    Recipe,
    RecipeIngredient,
    RecipeStep,
)
from .utils import clean_ingredient_name, normalize_ingredient_name


class IngredientAutocompleteWidget(forms.TextInput):
    """Text input that displays available ingredients as suggestions."""

    def __init__(self, attrs=None):
        default_attrs = {
            "list": "ingredient-suggestions",
            "autocomplete": "off",
            "placeholder": "Search or enter an ingredient",
        }
        if attrs:
            default_attrs.update(attrs)

        super().__init__(attrs=default_attrs)


class RecipeForm(forms.ModelForm):
    class Meta:
        model = Recipe
        fields = (
            "title",
            "description",
            "visibility",
            "preparation_time",
            "cooking_time",
            "servings",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Enter recipe title"}),
            "description": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Describe your recipe"}
            ),
            "preparation_time": forms.NumberInput(attrs={"min": 0}),
            "cooking_time": forms.NumberInput(attrs={"min": 0}),
            "servings": forms.NumberInput(attrs={"min": 1}),
        }


class RecipeIngredientForm(forms.ModelForm):
    ingredient_name = forms.CharField(
        max_length=150,
        label="Ingredient",
        widget=IngredientAutocompleteWidget(),
    )

    class Meta:
        model = RecipeIngredient
        fields = ("quantity", "unit", "notes")
        widgets = {
            "quantity": forms.NumberInput(attrs={"min": "0.001", "step": "0.001"}),
            "notes": forms.TextInput(attrs={"placeholder": "Optional notes"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk:
            self.fields["ingredient_name"].initial = self.instance.ingredient.name

    def clean_ingredient_name(self):
        name = clean_ingredient_name(self.cleaned_data["ingredient_name"])

        if not name:
            raise forms.ValidationError("Please enter an ingredient name.")

        return name

    def save(self, commit=True):
        ingredient_name = self.cleaned_data["ingredient_name"]
        normalized_name = normalize_ingredient_name(ingredient_name)

        ingredient, _ = Ingredient.objects.get_or_create(
            normalized_name=normalized_name,
            defaults={"name": ingredient_name},
        )

        self.instance.ingredient = ingredient

        return super().save(commit=commit)


class RecipeStepForm(forms.ModelForm):
    step_number = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={"min": 1}),
    )

    class Meta:
        model = RecipeStep
        fields = ("step_number", "instruction")
        widgets = {
            "instruction": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Describe this cooking step",
                }
            ),
        }

    def _get_validation_exclusions(self):
        exclude = super()._get_validation_exclusions()
        exclude.add("step_number")
        return exclude

    def validate_unique(self):
        """Validate step-number uniqueness across the complete formset."""


RecipeIngredientFormSet = inlineformset_factory(
    Recipe,
    RecipeIngredient,
    form=RecipeIngredientForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)


RecipeStepFormSet = inlineformset_factory(
    Recipe,
    RecipeStep,
    form=RecipeStepForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)

RecipeStepFormSet = inlineformset_factory(
    Recipe,
    RecipeStep,
    form=RecipeStepForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
    max_num=50,
    validate_max=True,
)
