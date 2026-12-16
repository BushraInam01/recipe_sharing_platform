def clean_ingredient_name(value):
    """Trim the name and collapse repeated inner whitespace."""
    return " ".join(value.split())


def normalize_ingredient_name(value):
    """Return a lowercase, singular-form key used to match ingredients.

    "Tomatoes", "tomato" and "  TOMATO " all become "tomato", so the
    same ingredient is never stored (or searched) twice.
    """
    words = value.casefold().split()
    normalized_words = []

    for word in words:
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 4 and word.endswith("oes"):
            word = word[:-2]
        elif (
            len(word) > 3
            and word.endswith("s")
            and not word.endswith(("ss", "us", "is"))
        ):
            word = word[:-1]

        normalized_words.append(word)

    return " ".join(normalized_words)
