
from django.db import DEFAULT_DB_ALIAS, migrations


def clean_name(value):
    return " ".join(value.split())


def normalize_name(value):
    words = clean_name(value).casefold().split()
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


def normalize_and_merge_ingredients(apps, schema_editor):
    Ingredient = apps.get_model("recipes", "Ingredient")
    RecipeIngredient = apps.get_model("recipes", "RecipeIngredient")
    NutritionRecord = apps.get_model("nutrition", "NutritionRecord")

    database = (
        schema_editor.connection.alias
        if schema_editor is not None
        else DEFAULT_DB_ALIAS
    )

    ingredients = list(
        Ingredient.objects.using(database).order_by("pk")
    )

    groups = {}

    for ingredient in ingredients:
        cleaned = clean_name(ingredient.name)
        normalized = normalize_name(cleaned)
        groups.setdefault(normalized, []).append(ingredient)

    for normalized, duplicates in groups.items():
        canonical = min(
            duplicates,
            key=lambda item: (
                clean_name(item.name).casefold() != normalized,
                item.pk,
            ),
        )

        duplicate_ids = [
            item.pk for item in duplicates if item.pk != canonical.pk
        ]

        if duplicate_ids:
            nutrition_records = list(
                NutritionRecord.objects.using(database)
                .filter(ingredient_id__in=duplicate_ids)
                .order_by("-fetched_at", "-pk")
            )

            existing_record = (
                NutritionRecord.objects.using(database)
                .filter(ingredient_id=canonical.pk)
                .first()
            )

            if nutrition_records:
                latest_record = nutrition_records[0]

                if (
                    existing_record is None
                    or latest_record.fetched_at > existing_record.fetched_at
                ):
                    if existing_record is not None:
                        existing_record.delete(using=database)

                    latest_record.ingredient_id = canonical.pk
                    latest_record.save(
                        using=database,
                        update_fields=["ingredient"],
                    )

            RecipeIngredient.objects.using(database).filter(
                ingredient_id__in=duplicate_ids
            ).update(ingredient_id=canonical.pk)

            NutritionRecord.objects.using(database).filter(
                ingredient_id__in=duplicate_ids
            ).delete()

            Ingredient.objects.using(database).filter(
                pk__in=duplicate_ids
            ).delete()

        canonical.name = clean_name(canonical.name)
        canonical.normalized_name = normalized
        canonical.save(
            using=database,
            update_fields=["name", "normalized_name"],
        )


class Migration(migrations.Migration):
    dependencies = [
        ("recipes", "0003_recipe_deleted_at"),
        ("nutrition", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            normalize_and_merge_ingredients,
            migrations.RunPython.noop,
        ),
    ]
