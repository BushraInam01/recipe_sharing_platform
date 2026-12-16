from django.urls import path

from .views import (
    MealPlanEntryCreateView,
    MealPlanEntryDeleteView,
    WeeklyMealPlanCreateView,
    WeeklyMealPlanDetailView,
    WeeklyMealPlanListView,
    shopping_list_pdf_export,
    shopping_list_txt_export,
    shopping_list_view,
)

app_name = "planner"

urlpatterns = [
    path("", WeeklyMealPlanListView.as_view(), name="list"),
    path("create/", WeeklyMealPlanCreateView.as_view(), name="create"),
    path("<int:pk>/", WeeklyMealPlanDetailView.as_view(), name="detail"),
    path("<int:plan_pk>/add-meal/", MealPlanEntryCreateView.as_view(), name="add-meal"),
    path(
        "meal/<int:pk>/delete/", MealPlanEntryDeleteView.as_view(), name="delete-meal"
    ),
    path("<int:plan_pk>/shopping-list/", shopping_list_view, name="shopping-list"),
    path(
        "<int:plan_pk>/shopping-list/txt/",
        shopping_list_txt_export,
        name="shopping-list-txt",
    ),
    path(
        "<int:plan_pk>/shopping-list/pdf/",
        shopping_list_pdf_export,
        name="shopping-list-pdf",
    ),
]
