from datetime import timedelta
from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, DetailView, ListView
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .forms import MealPlanEntryForm, WeeklyMealPlanForm
from .models import MealPlanEntry, WeeklyMealPlan
from .services import build_shopping_list


class WeeklyMealPlanListView(LoginRequiredMixin, ListView):
    model = WeeklyMealPlan
    template_name = "planner/weekly_plan_list.html"
    context_object_name = "meal_plans"
    ordering = ["-week_start_date"]

    def get_queryset(self):
        return WeeklyMealPlan.objects.filter(user=self.request.user)


class WeeklyMealPlanCreateView(LoginRequiredMixin, CreateView):
    model = WeeklyMealPlan
    form_class = WeeklyMealPlanForm
    template_name = "planner/weekly_plan_form.html"

    def form_valid(self, form):
        week_start_date = form.cleaned_data["week_start_date"]

        meal_plan, created = WeeklyMealPlan.objects.get_or_create(
            user=self.request.user,
            week_start_date=week_start_date,
        )

        if created:
            messages.success(
                self.request,
                "Your weekly meal plan has been created.",
            )
        else:
            messages.info(
                self.request,
                "A meal plan already exists for this week.",
            )

        return redirect(
            "planner:detail",
            pk=meal_plan.pk,
        )


class WeeklyMealPlanDetailView(LoginRequiredMixin, DetailView):
    model = WeeklyMealPlan
    template_name = "planner/weekly_plan_detail.html"
    context_object_name = "meal_plan"

    def get_queryset(self):
        return WeeklyMealPlan.objects.filter(user=self.request.user).prefetch_related(
            "entries__recipe",
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        meal_plan = self.object
        entries = list(
            meal_plan.entries.filter(
                Q(recipe__visibility="public") | Q(recipe__author=self.request.user)
            ).select_related("recipe")
        )
        days = []

        for day_number in range(7):
            current_date = meal_plan.week_start_date + timedelta(days=day_number)

            day_entries = [
                entry for entry in entries if entry.meal_date == current_date
            ]

            days.append(
                {
                    "date": current_date,
                    "entries": day_entries,
                }
            )

        context["days"] = days

        return context


class MealPlanEntryCreateView(LoginRequiredMixin, CreateView):
    model = MealPlanEntry
    form_class = MealPlanEntryForm
    template_name = "planner/meal_entry_form.html"

    def get_meal_plan(self):
        return get_object_or_404(
            WeeklyMealPlan,
            pk=self.kwargs["plan_pk"],
            user=self.request.user,
        )

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        kwargs["meal_plan"] = self.get_meal_plan()
        kwargs["recipe_search"] = self.request.GET.get("q", "")
        return kwargs

    def form_valid(self, form):
        entry = form.save(commit=False)
        entry.meal_plan = self.get_meal_plan()
        entry.save()

        messages.success(
            self.request,
            "Meal has been added to your weekly plan.",
        )

        return redirect(
            "planner:detail",
            pk=entry.meal_plan_id,
        )


class MealPlanEntryDeleteView(LoginRequiredMixin, DeleteView):
    model = MealPlanEntry
    template_name = "planner/meal_entry_confirm_delete.html"
    context_object_name = "entry"

    def get_queryset(self):
        return MealPlanEntry.objects.filter(meal_plan__user=self.request.user)

    def get_success_url(self):
        messages.success(
            self.request,
            "Meal has been removed from your weekly plan.",
        )

        return reverse(
            "planner:detail",
            kwargs={"pk": self.object.meal_plan_id},
        )


def get_user_meal_plan(plan_pk, user):
    return get_object_or_404(
        WeeklyMealPlan,
        pk=plan_pk,
        user=user,
    )


def format_shopping_quantity(quantity):
    return format(quantity.normalize(), "f")


@login_required
def shopping_list_view(request, plan_pk):
    meal_plan = get_user_meal_plan(plan_pk, request.user)
    shopping_items = build_shopping_list(meal_plan)

    return render(
        request,
        "planner/shopping_list.html",
        {
            "meal_plan": meal_plan,
            "shopping_items": shopping_items,
        },
    )


@login_required
def shopping_list_txt_export(request, plan_pk):
    meal_plan = get_user_meal_plan(plan_pk, request.user)
    shopping_items = build_shopping_list(meal_plan)

    lines = [
        "WEEKLY SHOPPING LIST",
        f"Week starting: {meal_plan.week_start_date}",
        "",
    ]

    if shopping_items:
        for item in shopping_items:
            line = (
                f"- {item['ingredient']}: "
                f"{format_shopping_quantity(item['quantity'])} "
                f"{item['unit']}"
            )

            if item["notes"]:
                line += f" ({item['notes']})"

            lines.append(line)
    else:
        lines.append("No ingredients in this shopping list.")

    response = HttpResponse(
        "\n".join(lines),
        content_type="text/plain; charset=utf-8",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="shopping-list-{meal_plan.pk}.txt"'
    )

    return response


@login_required
def shopping_list_pdf_export(request, plan_pk):
    meal_plan = get_user_meal_plan(plan_pk, request.user)
    shopping_items = build_shopping_list(meal_plan)

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=45,
        bottomMargin=45,
    )

    styles = getSampleStyleSheet()
    story = [
        Paragraph("Weekly Shopping List", styles["Title"]),
        Spacer(1, 12),
        Paragraph(
            f"Week starting: {meal_plan.week_start_date}",
            styles["Normal"],
        ),
        Spacer(1, 20),
    ]

    if shopping_items:
        table_data = [
            [
                Paragraph("<b>Ingredient</b>", styles["Normal"]),
                Paragraph("<b>Quantity</b>", styles["Normal"]),
                Paragraph("<b>Notes</b>", styles["Normal"]),
            ]
        ]

        for item in shopping_items:
            quantity_text = (
                f"{format_shopping_quantity(item['quantity'])} {item['unit']}"
            )

            table_data.append(
                [
                    Paragraph(escape(item["ingredient"]), styles["Normal"]),
                    Paragraph(escape(quantity_text), styles["Normal"]),
                    Paragraph(escape(item["notes"] or "-"), styles["Normal"]),
                ]
            )

        table = Table(
            table_data,
            colWidths=[210, 110, 150],
            repeatRows=1,
        )

        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )

        story.append(table)
    else:
        story.append(
            Paragraph(
                "No ingredients in this shopping list.",
                styles["Normal"],
            )
        )

    document.build(story)

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/pdf",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="shopping-list-{meal_plan.pk}.pdf"'
    )

    buffer.close()

    return response
