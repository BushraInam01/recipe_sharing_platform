from django import forms
from recipes.models import Ingredient

class NutritionSearchForm(forms.Form):
    ingredient = forms.ModelChoiceField(
        queryset=Ingredient.objects.none(),
        label="Select Ingredient",
        empty_label="Choose an ingredient",
        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["ingredient"].queryset = (
            Ingredient.objects.order_by("name")
        )
