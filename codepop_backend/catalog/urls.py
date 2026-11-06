from django.urls import path

from . import views

urlpatterns = [
    path("catalog/menu/", views.MenuView.as_view(), name="catalog-menu"),
    path("catalog/ingredients/", views.IngredientsView.as_view(), name="catalog-ingredients"),
    path("catalog/drinks/", views.DrinksView.as_view(), name="catalog-drinks"),
    path("catalog/drinks/<uuid:drink_id>/", views.DrinkDetailView.as_view(), name="catalog-drink-detail"),
    path("stores/<uuid:store_id>/inventory/", views.StoreInventoryView.as_view(), name="store-inventory"),
]
