from django import forms

class IngredientSearchForm(forms.Form):
    ingredients = forms.CharField(
        label="Available ingredients",
        max_length=500,
        required=True,
        help_text="Enter ingredients separated by commas, e.g. chicken, onion, tomato.",
        widget=forms.TextInput(
            attrs={
                "placeholder": "chicken, onion, tomato",
                "autocomplete": "off",
            }
        ),
    )

    match_mode = forms.ChoiceField(
        label="Match recipes",
        choices=[
            ("any", "Any of these ingredients"),
            ("all", "All of these ingredients"),
        ],
        initial="any",
        required=True,
    )

    def clean_ingredients(self):
        raw_value = self.cleaned_data["ingredients"]

        ingredients = [
            item.strip()
            for item in raw_value.split(",")
            if item.strip()
        ]

        normalized = []
        seen = set()

        for ingredient in ingredients:
            key = ingredient.casefold()

            if key not in seen:
                seen.add(key)
                normalized.append(ingredient)

        if not normalized:
            raise forms.ValidationError(
                "Please enter at least one ingredient."
            )

        if len(normalized) > 20:
            raise forms.ValidationError(
                "You can search for up to 20 ingredients at a time."
            )

        return normalized


class RecipeFullTextSearchForm(forms.Form):
    query = forms.CharField(
        label="Search recipes",
        max_length=200,
        required=True,
        help_text="Search by recipe title, description, or ingredients.",
        widget=forms.TextInput(
            attrs={
                "placeholder": "e.g. spicy chicken curry",
                "autocomplete": "off",
            }
        ),
    )

    def clean_query(self):
        query = self.cleaned_data["query"].strip()

        if not query:
            raise forms.ValidationError(
                "Please enter a search term."
            )

        return query
