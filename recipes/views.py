from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .forms import RecipeForm, RecipeIngredientFormSet, RecipeStepFormSet
from .models import (
    Ingredient,
    Recipe,
    RecipeIngredient,
    RecipeStep,
    SavedRecipe,
)


class RecipeListView(ListView):
    model = Recipe
    template_name = "recipes/recipe_list.html"
    context_object_name = "recipes"

    def get_queryset(self):
        return (
            Recipe.objects
            .filter(visibility=Recipe.Visibility.PUBLIC)
            .select_related("author")
            .prefetch_related(
                "recipe_ingredients__ingredient",
                "steps",
            )
        )


class RecipeCreateView(LoginRequiredMixin, CreateView):
    model = Recipe
    form_class = RecipeForm
    template_name = "recipes/recipe_form.html"
    success_url = reverse_lazy("recipes:my-recipes")
    login_url = reverse_lazy("accounts:login")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        instance = self.object or Recipe()

        if "ingredient_formset" not in context:
            context["ingredient_formset"] = RecipeIngredientFormSet(
                self.request.POST or None,
                instance=instance,
                prefix="ingredients",
            )

        if "step_formset" not in context:
            context["step_formset"] = RecipeStepFormSet(
                self.request.POST or None,
                instance=instance,
                prefix="steps",
            )

        context["available_ingredients"] = (
            Ingredient.objects.order_by("name").values_list("name", flat=True)
        )
        context["is_edit"] = False
        return context

    def form_valid(self, form):
        context = self.get_context_data(form=form)
        ingredient_formset = context["ingredient_formset"]
        step_formset = context["step_formset"]

        if not ingredient_formset.is_valid() or not step_formset.is_valid():
            return self.render_to_response(context)

        with transaction.atomic():
            self.object = form.save(commit=False)
            self.object.author = self.request.user
            self.object.save()

            ingredient_formset.instance = self.object
            ingredient_formset.save()

            step_formset.instance = self.object
            step_formset.save()

        messages.success(
            self.request,
            "Your recipe has been created successfully.",
        )
        return super().form_valid(form)


class RecipeUpdateView(LoginRequiredMixin, UpdateView):
    model = Recipe
    form_class = RecipeForm
    template_name = "recipes/recipe_form.html"
    login_url = reverse_lazy("accounts:login")

    def get_queryset(self):
        return Recipe.objects.filter(author=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        if "ingredient_formset" not in context:
            context["ingredient_formset"] = RecipeIngredientFormSet(
                self.request.POST or None,
                instance=self.object,
                prefix="ingredients",
            )

        if "step_formset" not in context:
            context["step_formset"] = RecipeStepFormSet(
                self.request.POST or None,
                instance=self.object,
                prefix="steps",
            )

        context["available_ingredients"] = (
            Ingredient.objects.order_by("name").values_list("name", flat=True)
        )
        context["is_edit"] = True
        return context

    def form_valid(self, form):
        context = self.get_context_data(form=form)
        ingredient_formset = context["ingredient_formset"]
        step_formset = context["step_formset"]

        if not ingredient_formset.is_valid() or not step_formset.is_valid():
            return self.render_to_response(context)

        with transaction.atomic():
            self.object = form.save()

            ingredient_formset.instance = self.object
            ingredient_formset.save()

            step_formset.instance = self.object
            step_formset.save()

        messages.success(
            self.request,
            "Your recipe has been updated successfully.",
        )
        return redirect("recipes:detail", pk=self.object.pk)


class RecipeDeleteView(LoginRequiredMixin, DeleteView):
    model = Recipe
    template_name = "recipes/recipe_confirm_delete.html"
    success_url = reverse_lazy("recipes:my-recipes")
    login_url = reverse_lazy("accounts:login")

    def get_queryset(self):
        return Recipe.objects.filter(author=self.request.user)

    def form_valid(self, form):
        recipe_pk = self.object.pk

        try:
            with transaction.atomic():
                self.object.delete()
        except ProtectedError:
            messages.error(
                self.request,
                "This recipe cannot be deleted because it is used "
                "in one or more meal plans. Remove it from those meal "
                "plans first.",
            )
            return redirect("recipes:detail", pk=recipe_pk)

        messages.success(
            self.request,
            "Your recipe has been deleted successfully.",
        )
        return redirect(self.success_url)


class MyRecipesView(LoginRequiredMixin, ListView):
    model = Recipe
    template_name = "recipes/my_recipes.html"
    context_object_name = "recipes"
    login_url = reverse_lazy("accounts:login")

    def get_queryset(self):
        return (
            Recipe.objects
            .filter(author=self.request.user)
            .select_related("author")
            .prefetch_related("recipe_ingredients__ingredient", "steps")
        )


class RecipeDetailView(DetailView):
    model = Recipe
    template_name = "recipes/recipe_detail.html"
    context_object_name = "recipe"

    def get_queryset(self):
        queryset = (
            Recipe.objects
            .select_related("author")
            .prefetch_related("recipe_ingredients__ingredient", "steps")
        )

        if self.request.user.is_authenticated:
            return queryset.filter(
                Q(visibility=Recipe.Visibility.PUBLIC)
                | Q(author=self.request.user)
            )

        return queryset.filter(visibility=Recipe.Visibility.PUBLIC)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["saved_recipe"] = None

        if self.request.user.is_authenticated:
            context["saved_recipe"] = SavedRecipe.objects.filter(
                user=self.request.user,
                recipe=self.object,
            ).first()

        return context


class SaveRecipeView(LoginRequiredMixin, View):
    login_url = reverse_lazy("accounts:login")

    def post(self, request, pk):
        recipe = get_object_or_404(
            Recipe.objects.filter(
                Q(visibility=Recipe.Visibility.PUBLIC)
                | Q(author=request.user)
            ),
            pk=pk,
        )

        saved_recipe, created = SavedRecipe.objects.get_or_create(
            user=request.user,
            recipe=recipe,
        )

        if created:
            messages.success(request, "Recipe saved successfully.")
        else:
            messages.info(request, "You have already saved this recipe.")

        return redirect("recipes:detail", pk=recipe.pk)


class UnsaveRecipeView(LoginRequiredMixin, View):
    login_url = reverse_lazy("accounts:login")

    def post(self, request, pk):
        saved_recipe = get_object_or_404(
            SavedRecipe.objects.select_related("recipe"),
            pk=pk,
            user=request.user,
        )

        recipe_id = saved_recipe.recipe_id
        saved_recipe.delete()

        messages.success(request, "Recipe removed from your saved recipes.")
        return redirect("recipes:detail", pk=recipe_id)


class SavedRecipesView(LoginRequiredMixin, ListView):
    model = SavedRecipe
    template_name = "recipes/saved_recipes.html"
    context_object_name = "saved_recipes"
    login_url = reverse_lazy("accounts:login")

    def get_queryset(self):
        return (
            SavedRecipe.objects
            .filter(user=self.request.user)
            .filter(
                Q(recipe__visibility=Recipe.Visibility.PUBLIC)
                | Q(recipe__author=self.request.user)
            )
            .select_related("recipe", "recipe__author")
            .prefetch_related(
                "recipe__recipe_ingredients__ingredient",
                "recipe__steps",
            )
        )


class ForkRecipeView(LoginRequiredMixin, View):
    login_url = reverse_lazy("accounts:login")

    def post(self, request, pk):
        source_recipe = get_object_or_404(
            Recipe.objects.filter(
                Q(visibility=Recipe.Visibility.PUBLIC)
                | Q(author=request.user)
            ),
            pk=pk,
        )

        with transaction.atomic():
            forked_recipe = Recipe.objects.create(
                author=request.user,
                title=source_recipe.title,
                description=source_recipe.description,
                visibility=Recipe.Visibility.PRIVATE,
                preparation_time=source_recipe.preparation_time,
                cooking_time=source_recipe.cooking_time,
                servings=source_recipe.servings,
                parent_recipe=source_recipe,
            )

            RecipeIngredient.objects.bulk_create(
                [
                    RecipeIngredient(
                        recipe=forked_recipe,
                        ingredient=item.ingredient,
                        quantity=item.quantity,
                        unit=item.unit,
                        notes=item.notes,
                    )
                    for item in source_recipe.recipe_ingredients.all()
                ]
            )

            RecipeStep.objects.bulk_create(
                [
                    RecipeStep(
                        recipe=forked_recipe,
                        step_number=step.step_number,
                        instruction=step.instruction,
                    )
                    for step in source_recipe.steps.all()
                ]
            )

        messages.success(
            request,
            "Recipe forked successfully. Your copy is private.",
        )

        return redirect("recipes:detail", pk=forked_recipe.pk)