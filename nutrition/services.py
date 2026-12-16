import json
import re
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction

from .models import NutritionRecord

USDA_BASE_URL = "https://api.nal.usda.gov/fdc/v1"
REQUEST_TIMEOUT = 10


class USDAAPIError(Exception):
    """Raised when USDA API requests fail."""


def _make_api_request(endpoint, params=None):
    api_key = settings.USDA_API_KEY
    if not api_key:
        raise USDAAPIError("USDA API key is not configured.")

    query_params = {"api_key": api_key, **(params or {})}
    url = f"{USDA_BASE_URL}/{endpoint}?{urlencode(query_params)}"
    request = Request(url, headers={"Accept": "application/json"})

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code == 429:
            raise USDAAPIError(
                "USDA API rate limit reached. Try again later."
            ) from None
        raise USDAAPIError(f"USDA API request failed (HTTP {error.code}).") from None
    except (URLError, TimeoutError, OSError):
        raise USDAAPIError("Unable to connect to USDA API. Please try again.") from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise USDAAPIError("USDA API returned an invalid response.") from None


def _normalize_word(word):
    """Normalize common English plural forms to singular."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"

    if len(word) > 4 and word.endswith("oes"):
        return word[:-2]

    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]

    return word


def _get_words(value):
    words = re.findall(r"[a-z0-9]+", value.casefold())
    return {_normalize_word(word) for word in words}


def _is_relevant_food(query, description):
    query_words = _get_words(query)
    description_words = _get_words(description)

    if not query_words.issubset(description_words):
        return False

    normalized_query = " ".join(
        _normalize_word(word) for word in re.findall(r"[a-z0-9]+", query.casefold())
    )

    if normalized_query == "water":
        return bool(description_words.intersection({"bottled", "tap"}))

    if normalized_query == "chicken":
        excluded_words = {
            "meatless",
            "spread",
            "fat",
            "frankfurter",
            "tender",
            "bologna",
            "bratwurst",
            "sausage",
            "nugget",
            "patty",
            "canned",
        }
        return not description_words.intersection(excluded_words)

    return True


def search_usda_foods(query):
    query = query.strip()

    if not query:
        raise ValueError("Food search term cannot be empty.")

    data = _make_api_request(
        "foods/search",
        {
            "query": query,
            "dataType": "Foundation,SR Legacy",
            "pageSize": 10,
        },
    )

    foods = data.get("foods", [])

    return [
        {
            "fdc_id": food.get("fdcId"),
            "description": food.get("description", ""),
            "data_type": food.get("dataType", ""),
        }
        for food in foods
        if (
            food.get("fdcId")
            and food.get("description")
            and _is_relevant_food(query, food["description"])
        )
    ]


def fetch_usda_food_details(fdc_id):
    if isinstance(fdc_id, bool) or not isinstance(fdc_id, int) or fdc_id <= 0:
        raise ValueError("Invalid USDA Food ID.")

    return _make_api_request(f"food/{fdc_id}")


def extract_nutrients(food_data):
    nutrient_mapping = {
        1008: "calories_per_100g",
        1003: "protein_per_100g",
        1005: "carbohydrates_per_100g",
        1004: "fat_per_100g",
    }

    nutrients = {field: None for field in nutrient_mapping.values()}
    calorie_fallback = None

    for item in food_data.get("foodNutrients", []):
        nutrient = item.get("nutrient", {})
        nutrient_id = nutrient.get("id")
        amount = item.get("amount")

        if amount is None:
            continue

        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError):
            continue

        if not value.is_finite() or value < 0:
            continue

        field = nutrient_mapping.get(nutrient_id)

        if field:
            nutrients[field] = value
        elif nutrient_id in {2047, 2048}:
            if calorie_fallback is None:
                calorie_fallback = value

    if nutrients["calories_per_100g"] is None:
        nutrients["calories_per_100g"] = calorie_fallback

    return nutrients


def nutrition_record_is_complete(record):
    return record is not None and all(
        value is not None
        for value in (
            record.calories_per_100g,
            record.protein_per_100g,
            record.carbohydrates_per_100g,
            record.fat_per_100g,
        )
    )


@transaction.atomic
def cache_nutrition_record(ingredient, food_data, *, allow_overwrite=False):
    fdc_id = food_data.get("fdcId")

    if isinstance(fdc_id, bool) or not isinstance(fdc_id, int) or fdc_id <= 0:
        raise ValueError("USDA response has an invalid Food ID.")

    nutrients = extract_nutrients(food_data)

    # Lock the ingredient row so simultaneous requests cannot both
    # replace or create its shared nutrition record.
    type(ingredient).objects.select_for_update().get(pk=ingredient.pk)

    record = (
        NutritionRecord.objects.select_for_update()
        .filter(ingredient=ingredient)
        .first()
    )

    if nutrition_record_is_complete(record) and not allow_overwrite:
        raise PermissionError(
            "Complete nutrition data already exists for this ingredient."
        )

    if record is None:
        record = NutritionRecord.objects.create(
            ingredient=ingredient,
            source="USDA FoodData Central",
            source_food_id=fdc_id,
            **nutrients,
        )
    else:
        record.source = "USDA FoodData Central"
        record.source_food_id = fdc_id

        for field, value in nutrients.items():
            setattr(record, field, value)

        record.save()

    if ingredient.usda_fdc_id != fdc_id:
        ingredient.usda_fdc_id = fdc_id
        ingredient.save(update_fields=["usda_fdc_id"])

    return record
