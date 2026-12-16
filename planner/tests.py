from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import CustomUser
from planner.forms import MealPlanEntryForm, WeeklyMealPlanForm
from planner.models import MealPlanEntry, WeeklyMealPlan
from recipes.models import Recipe


class WeeklyMealPlanModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="planner@example.com",
            full_name="Planner User",
            password="StrongPassword@123",
        )

        self.monday = date(2026, 12, 7)

    def test_weekly_plan_can_be_created_for_monday(self):
        plan = WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=self.monday,
        )

        self.assertEqual(plan.user, self.user)
        self.assertEqual(plan.week_start_date, self.monday)

    def test_weekly_plan_rejects_non_monday_start_date(self):
        plan = WeeklyMealPlan(
            user=self.user,
            week_start_date=date(2026, 12, 8),
        )

        with self.assertRaises(ValidationError):
            plan.full_clean()

    def test_user_cannot_have_duplicate_weekly_plans(self):
        WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=self.monday,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            WeeklyMealPlan.objects.create(
                user=self.user,
                week_start_date=self.monday,
            )

    def test_different_users_can_have_plans_for_same_week(self):
        other_user = CustomUser.objects.create_user(
            email="otherplanner@example.com",
            full_name="Other Planner",
            password="StrongPassword@123",
        )

        first_plan = WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=self.monday,
        )

        second_plan = WeeklyMealPlan.objects.create(
            user=other_user,
            week_start_date=self.monday,
        )

        self.assertNotEqual(first_plan.pk, second_plan.pk)

    def test_weekly_plan_string_representation(self):
        plan = WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=self.monday,
        )

        self.assertIn(self.user.email, str(plan))
        self.assertIn(str(self.monday), str(plan))


class MealPlanEntryModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="mealplanner@example.com",
            full_name="Meal Planner",
            password="StrongPassword@123",
        )

        self.recipe = Recipe.objects.create(
            author=self.user,
            title="Chicken Curry",
            description="Homemade chicken curry.",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=15,
            cooking_time=30,
            servings=4,
        )

        self.plan = WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=date(2026, 12, 7),
        )

    def test_valid_meal_plan_entry_can_be_created(self):
        entry = MealPlanEntry.objects.create(
            meal_plan=self.plan,
            recipe=self.recipe,
            meal_date=date(2026, 12, 9),
            meal_type=MealPlanEntry.MealType.LUNCH,
            servings=2,
        )

        self.assertEqual(entry.meal_plan, self.plan)
        self.assertEqual(entry.recipe, self.recipe)
        self.assertEqual(entry.servings, 2)

    def test_entry_rejects_date_outside_selected_week(self):
        entry = MealPlanEntry(
            meal_plan=self.plan,
            recipe=self.recipe,
            meal_date=date(2026, 12, 14),
            meal_type=MealPlanEntry.MealType.DINNER,
            servings=2,
        )

        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_entry_rejects_zero_servings(self):
        entry = MealPlanEntry(
            meal_plan=self.plan,
            recipe=self.recipe,
            meal_date=date(2026, 12, 9),
            meal_type=MealPlanEntry.MealType.LUNCH,
            servings=0,
        )

        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_entry_rejects_invalid_meal_type(self):
        entry = MealPlanEntry(
            meal_plan=self.plan,
            recipe=self.recipe,
            meal_date=date(2026, 12, 9),
            meal_type="snack",
            servings=2,
        )

        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_entry_string_representation(self):
        entry = MealPlanEntry.objects.create(
            meal_plan=self.plan,
            recipe=self.recipe,
            meal_date=date(2026, 12, 9),
            meal_type=MealPlanEntry.MealType.DINNER,
            servings=2,
        )

        self.assertIn("Chicken Curry", str(entry))
        self.assertIn("Dinner", str(entry))


class PlannerFormTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="formuser@example.com",
            full_name="Form User",
            password="StrongPassword@123",
        )

        self.other_user = CustomUser.objects.create_user(
            email="otherformuser@example.com",
            full_name="Other Form User",
            password="StrongPassword@123",
        )

        self.public_recipe = Recipe.objects.create(
            author=self.other_user,
            title="Public Curry",
            description="Public recipe.",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=10,
            cooking_time=20,
            servings=4,
        )

        self.own_private_recipe = Recipe.objects.create(
            author=self.user,
            title="My Private Rice",
            description="Private recipe.",
            visibility=Recipe.Visibility.PRIVATE,
            preparation_time=10,
            cooking_time=20,
            servings=2,
        )

        self.other_private_recipe = Recipe.objects.create(
            author=self.other_user,
            title="Other Private Recipe",
            description="Not accessible.",
            visibility=Recipe.Visibility.PRIVATE,
            preparation_time=10,
            cooking_time=20,
            servings=2,
        )

        self.week_start = date(2026, 12, 7)

        self.plan = WeeklyMealPlan.objects.create(
            user=self.user,
            week_start_date=self.week_start,
        )

    def test_weekly_form_accepts_monday(self):
        form = WeeklyMealPlanForm(
            data={
                "week_start_date": "2026-12-07",
            }
        )

        self.assertTrue(form.is_valid())

    def test_weekly_form_rejects_non_monday(self):
        form = WeeklyMealPlanForm(
            data={
                "week_start_date": "2026-12-08",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("week_start_date", form.errors)

    def test_entry_form_shows_public_and_own_private_recipes(self):
        form = MealPlanEntryForm(
            user=self.user,
            meal_plan=self.plan,
        )

        recipe_ids = set(form.fields["recipe"].queryset.values_list("id", flat=True))

        self.assertIn(self.public_recipe.pk, recipe_ids)
        self.assertIn(self.own_private_recipe.pk, recipe_ids)
        self.assertNotIn(self.other_private_recipe.pk, recipe_ids)

    def test_entry_form_accepts_valid_data(self):
        form = MealPlanEntryForm(
            data={
                "recipe": self.public_recipe.pk,
                "meal_date": "2026-12-09",
                "meal_type": "lunch",
                "servings": 2,
            },
            user=self.user,
            meal_plan=self.plan,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_entry_form_accepts_own_private_recipe(self):
        form = MealPlanEntryForm(
            data={
                "recipe": self.own_private_recipe.pk,
                "meal_date": "2026-12-09",
                "meal_type": "dinner",
                "servings": 2,
            },
            user=self.user,
            meal_plan=self.plan,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_entry_form_rejects_other_users_private_recipe(self):
        form = MealPlanEntryForm(
            data={
                "recipe": self.other_private_recipe.pk,
                "meal_date": "2026-12-09",
                "meal_type": "lunch",
                "servings": 2,
            },
            user=self.user,
            meal_plan=self.plan,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("recipe", form.errors)

    def test_entry_form_rejects_date_outside_week(self):
        form = MealPlanEntryForm(
            data={
                "recipe": self.public_recipe.pk,
                "meal_date": "2026-12-14",
                "meal_type": "lunch",
                "servings": 2,
            },
            user=self.user,
            meal_plan=self.plan,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("meal_date", form.errors)

    def test_entry_form_rejects_zero_servings(self):
        form = MealPlanEntryForm(
            data={
                "recipe": self.public_recipe.pk,
                "meal_date": "2026-12-09",
                "meal_type": "lunch",
                "servings": 0,
            },
            user=self.user,
            meal_plan=self.plan,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("servings", form.errors)
