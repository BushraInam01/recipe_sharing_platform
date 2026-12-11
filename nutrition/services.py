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
        raise USDAAPIError(
            "USDA API key is not configured."
        )

    query_params = {
        "api_key": api_key,
        **(params or {}),
    }

    url = (
        f"{USDA_BASE_URL}/{endpoint}"
        f"?{urlencode(query_params)}"
    )

    request = Request(
        url,
        headers={"Accept": "application/json"},
    )

    try:
        with urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            return json.loads(
                response.read().decode("utf-8")
            )

    except HTTPError as error:
        if error.code == 429:
            raise USDAAPIError(
                "USDA API rate limit reached. Try again later."
            ) from None

        raise USDAAPIError(
            f"USDA API request failed (HTTP {error.code})."
        ) from None

    except (URLError, TimeoutError, OSError):
        raise USDAAPIError(
            "Unable to connect to USDA API. Please try again."
        ) from None

    except (json.JSONDecodeError, UnicodeDecodeError):
        raise USDAAPIError(
            "USDA API returned an invalid response."
        ) from None


def _get_words(value):
    return set(
        re.findall(r"[a-z0-9]+", value.casefold())
    )


def _is_relevant_food(query, description):
    query_words = _get_words(query)
    description_words = _get_words(description)

    if not query_words.issubset(description_words):
        return False

    normalized_query = " ".join(
        re.findall(r"[a-z0-9]+", query.casefold())
    )

    if normalized_query == "water":
        return (
            "water" in description_words
            and bool(
                description_words.intersection(
                    {"bottled", "tap"}
                )
            )
        )

    if normalized_query == "chicken":
        excluded_words = {
            "meatless",
            "spread",
            "fat",
            "frankfurter",
            "tenders",
            "bologna",
            "bratwurst",
            "sausage",
            "nuggets",
            "nugget",
            "patty",
            "patties",
            "canned",
        }

        return (
            "chicken" in description_words
            and not description_words.intersection(
                excluded_words
            )
        )

    if normalized_query in {"cooking oil", "oil"}:
        return (
            "oil" in description_words
            and bool(
                description_words.intersection(
                    {"cooking", "salad"}
                )
            )
        )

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
            and _is_relevant_food(
                query,
                food["description"],
            )
        )
    ]


def fetch_usda_food_details(fdc_id):
    if (
        isinstance(fdc_id, bool)
        or not isinstance(fdc_id, int)
        or fdc_id <= 0
    ):
        raise ValueError("Invalid USDA Food ID.")

    return _make_api_request(f"food/{fdc_id}")


def extract_nutrients(food_data):
    nutrient_mapping = {
        1008: "calories_per_100g",
        1003: "protein_per_100g",
        1005: "carbohydrates_per_100g",
        1004: "fat_per_100g",
    }

    nutrients = {
        field: None
        for field in nutrient_mapping.values()
    }

    for item in food_data.get("foodNutrients", []):
        nutrient = item.get("nutrient", {})
        nutrient_id = nutrient.get("id")

        field = nutrient_mapping.get(nutrient_id)

        if not field:
            continue

        amount = item.get("amount")

        if amount is None:
            continue

        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError):
            continue

        if value.is_finite() and value >= 0:
            nutrients[field] = value

    return nutrients


@transaction.atomic
def cache_nutrition_record(ingredient, food_data):
    fdc_id = food_data.get("fdcId")

    if (
        isinstance(fdc_id, bool)
        or not isinstance(fdc_id, int)
        or fdc_id <= 0
    ):
        raise ValueError(
            "USDA response has an invalid Food ID."
        )

    nutrients = extract_nutrients(food_data)

    record, _ = NutritionRecord.objects.update_or_create(
        ingredient=ingredient,
        defaults={
            "source": "USDA FoodData Central",
            "source_food_id": fdc_id,
            **nutrients,
        },
    )

    if ingredient.usda_fdc_id != fdc_id:
        ingredient.usda_fdc_id = fdc_id
        ingredient.save(update_fields=["usda_fdc_id"])

    return record
