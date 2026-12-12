from datetime import date

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from planner.models import MealPlanEntry, WeeklyMealPlan
from recipes.models import Recipe


class PlannerViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="planner@example.com",
            full_name="Planner User",
            password="StrongPassword@123",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other@example.com",
            full_name="Other User",
            password="StrongPassword@123",
        )

        self.public_recipe = Recipe.objects.create(
            author=self.other_user,
            title="Public Chicken Curry",
            description="A public chicken curry recipe.",
            visibility=Recipe.Visibility.PUBLIC,
            preparation_time=15,
            cooking_time=30,
            servings=4,
        )

        self.own_private_recipe = Recipe.objects.create(
            author=self.user,
            title="My Private Rice",
            description="My private rice recipe.",
            visibility=Recipe.Visibility.PRIVATE,
            preparation_time=10,
            cooking_time=20,
            servings=2,
        )

        self.other_private_recipe = Recipe.objects.create(
            author=self.other_user,
            title="Other Private Recipe",
            description="Another user's private recipe.",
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

        self.entry = MealPlanEntry.objects.create(
            meal_plan=self.plan,
            recipe=self.public_recipe,
            meal_date=date(2026, 12, 9),
            meal_type=MealPlanEntry.MealType.LUNCH,
            servings=2,
        )

    def test_anonymous_user_is_redirected_from_planner_list(self):
        response = self.client.get(reverse("planner:list"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_anonymous_user_is_redirected_from_plan_detail(self):
        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": self.plan.pk})
        )

        self.assertEqual(response.status_code, 302)

    def test_user_sees_only_their_own_meal_plans(self):
        other_plan = WeeklyMealPlan.objects.create(
            user=self.other_user,
            week_start_date=self.week_start,
        )

        self.client.force_login(self.user)

        response = self.client.get(reverse("planner:list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["meal_plans"]),
            [self.plan],
        )
        self.assertNotContains(
            response,
            f'href="/planner/{other_plan.pk}/"',
        )

    def test_user_cannot_view_another_users_plan(self):
        other_plan = WeeklyMealPlan.objects.create(
            user=self.other_user,
            week_start_date=self.week_start,
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": other_plan.pk})
        )

        self.assertEqual(response.status_code, 404)

    def test_plan_detail_displays_all_seven_days(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": self.plan.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["days"]), 7)

        displayed_dates = [
            day["date"] for day in response.context["days"]
        ]

        self.assertEqual(
            displayed_dates,
            [
                date(2026, 12, 7),
                date(2026, 12, 8),
                date(2026, 12, 9),
                date(2026, 12, 10),
                date(2026, 12, 11),
                date(2026, 12, 12),
                date(2026, 12, 13),
            ],
        )

    def test_plan_detail_displays_planned_recipe(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": self.plan.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Chicken Curry")
        self.assertContains(response, "Lunch")

    def test_plan_detail_hides_recipe_that_became_private(self):
        self.public_recipe.visibility = Recipe.Visibility.PRIVATE
        self.public_recipe.save(update_fields=["visibility"])

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": self.plan.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Public Chicken Curry")

        displayed_entries = [
            entry
            for day in response.context["days"]
            for entry in day["entries"]
        ]

        self.assertNotIn(self.entry, displayed_entries)

    def test_plan_detail_keeps_own_private_recipe_visible(self):
        own_entry = MealPlanEntry.objects.create(
            meal_plan=self.plan,
            recipe=self.own_private_recipe,
            meal_date=date(2026, 12, 10),
            meal_type=MealPlanEntry.MealType.DINNER,
            servings=2,
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": self.plan.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Private Rice")

        displayed_entries = [
            entry
            for day in response.context["days"]
            for entry in day["entries"]
        ]

        self.assertIn(own_entry, displayed_entries)

    def test_plan_detail_preserves_deleted_public_recipe_history(self):
        self.public_recipe.deleted_at = timezone.now()
        self.public_recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": self.plan.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Chicken Curry")
        self.assertContains(response, "No longer available")

        displayed_entries = [
            entry
            for day in response.context["days"]
            for entry in day["entries"]
        ]

        self.assertIn(self.entry, displayed_entries)

    def test_plan_detail_displays_empty_days(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("planner:detail", kwargs={"pk": self.plan.pk})
        )

        self.assertContains(
            response,
            "No meals planned for this day.",
        )

    def test_anonymous_user_cannot_create_meal_plan(self):
        response = self.client.get(reverse("planner:create"))

        self.assertEqual(response.status_code, 302)

    def test_authenticated_user_can_create_weekly_plan(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("planner:create"),
            {
                "week_start_date": "2026-12-14",
            },
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            WeeklyMealPlan.objects.filter(
                user=self.user,
                week_start_date=date(2026, 12, 14),
            ).exists()
        )

    def test_creating_existing_week_does_not_duplicate_plan(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("planner:create"),
            {
                "week_start_date": "2026-12-07",
            },
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            WeeklyMealPlan.objects.filter(
                user=self.user,
                week_start_date=self.week_start,
            ).count(),
            1,
        )

    def test_user_can_add_public_recipe_to_their_plan(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:add-meal",
                kwargs={"plan_pk": self.plan.pk},
            ),
            {
                "recipe": self.public_recipe.pk,
                "meal_date": "2026-12-10",
                "meal_type": "dinner",
                "servings": 3,
            },
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            MealPlanEntry.objects.filter(
                meal_plan=self.plan,
                recipe=self.public_recipe,
                meal_date=date(2026, 12, 10),
                meal_type="dinner",
                servings=3,
            ).exists()
        )

    def test_user_can_add_own_private_recipe_to_their_plan(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:add-meal",
                kwargs={"plan_pk": self.plan.pk},
            ),
            {
                "recipe": self.own_private_recipe.pk,
                "meal_date": "2026-12-10",
                "meal_type": "lunch",
                "servings": 2,
            },
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            MealPlanEntry.objects.filter(
                meal_plan=self.plan,
                recipe=self.own_private_recipe,
            ).exists()
        )

    def test_user_cannot_add_another_users_private_recipe(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:add-meal",
                kwargs={"plan_pk": self.plan.pk},
            ),
            {
                "recipe": self.other_private_recipe.pk,
                "meal_date": "2026-12-10",
                "meal_type": "lunch",
                "servings": 2,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            MealPlanEntry.objects.filter(
                meal_plan=self.plan,
                recipe=self.other_private_recipe,
            ).exists()
        )

    def test_user_cannot_add_deleted_recipe_to_their_plan(self):
        self.public_recipe.deleted_at = timezone.now()
        self.public_recipe.save(update_fields=["deleted_at"])

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:add-meal",
                kwargs={"plan_pk": self.plan.pk},
            ),
            {
                "recipe": self.public_recipe.pk,
                "meal_date": "2026-12-10",
                "meal_type": "dinner",
                "servings": 2,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            MealPlanEntry.objects.filter(
                meal_plan=self.plan,
                recipe=self.public_recipe,
                meal_date=date(2026, 12, 10),
            ).exists()
        )

    def test_user_cannot_add_meal_to_another_users_plan(self):
        other_plan = WeeklyMealPlan.objects.create(
            user=self.other_user,
            week_start_date=self.week_start,
        )

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:add-meal",
                kwargs={"plan_pk": other_plan.pk},
            ),
            {
                "recipe": self.public_recipe.pk,
                "meal_date": "2026-12-10",
                "meal_type": "lunch",
                "servings": 2,
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_user_cannot_add_meal_outside_selected_week(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:add-meal",
                kwargs={"plan_pk": self.plan.pk},
            ),
            {
                "recipe": self.public_recipe.pk,
                "meal_date": "2026-12-14",
                "meal_type": "lunch",
                "servings": 2,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.plan.entries.count(), 1)

    def test_user_can_open_delete_confirmation_for_own_entry(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "planner:delete-meal",
                kwargs={"pk": self.entry.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Remove Meal")

    def test_user_can_delete_their_own_meal_entry(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:delete-meal",
                kwargs={"pk": self.entry.pk},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            MealPlanEntry.objects.filter(pk=self.entry.pk).exists()
        )

    def test_user_cannot_delete_another_users_meal_entry(self):
        other_plan = WeeklyMealPlan.objects.create(
            user=self.other_user,
            week_start_date=self.week_start,
        )

        other_entry = MealPlanEntry.objects.create(
            meal_plan=other_plan,
            recipe=self.public_recipe,
            meal_date=date(2026, 12, 9),
            meal_type=MealPlanEntry.MealType.DINNER,
            servings=2,
        )

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "planner:delete-meal",
                kwargs={"pk": other_entry.pk},
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            MealPlanEntry.objects.filter(pk=other_entry.pk).exists()
        )

    def test_get_request_does_not_delete_meal_entry(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "planner:delete-meal",
                kwargs={"pk": self.entry.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            MealPlanEntry.objects.filter(pk=self.entry.pk).exists()
        )