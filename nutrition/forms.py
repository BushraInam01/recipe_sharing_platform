from django import forms

from recipes.selectors import get_visible_ingredients


class NutritionSearchForm(forms.Form):
    ingredient = forms.ModelChoiceField(
        queryset=None,
        label="Select Ingredient",
        empty_label="Choose an ingredient",
        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        ),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Only ingredients from recipes the user may see, so names from
        # other people's private recipes never appear in the dropdown.
        self.fields["ingredient"].queryset = get_visible_ingredients(user).order_by(
            "name"
        )
