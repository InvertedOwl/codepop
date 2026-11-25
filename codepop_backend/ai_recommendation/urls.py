from django.urls import path

from . import views

urlpatterns = [
    path("ai/generate-drink/", views.GenerateDrinkView.as_view(), name="ai-generate-drink"),
    path("ai/recommendations/", views.RecommendationsView.as_view(), name="ai-recommendations"),
    path("ai/popular-ingredients/", views.PopularIngredientsView.as_view(), name="ai-popular-ingredients"),
    path("ai/drink-trends/", views.DrinkTrendsView.as_view(), name="ai-drink-trends"),
]
