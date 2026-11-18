from django.urls import path

from . import views

urlpatterns = [
    path("catalog/menu/", views.MenuView.as_view(), name="catalog-menu"),
    path("catalog/ingredients/", views.IngredientsView.as_view(), name="catalog-ingredients"),
    path("catalog/drinks/", views.DrinksView.as_view(), name="catalog-drinks"),
    path("catalog/drinks/<uuid:drink_id>/", views.DrinkDetailView.as_view(), name="catalog-drink-detail"),
    path("stores/<uuid:store_id>/inventory/", views.StoreInventoryView.as_view(), name="store-inventory"),
    path("stores/<uuid:store_id>/supply-requests/", views.SupplyRequestsView.as_view(), name="store-supply-requests"),
    path(
        "stores/<uuid:store_id>/forecasted-shortages/",
        views.ForecastedShortagesView.as_view(),
        name="store-forecasted-shortages",
    ),
    path("shipments/", views.ShipmentsView.as_view(), name="shipments"),
    path("shipments/<uuid:shipment_id>/status/", views.ShipmentStatusView.as_view(), name="shipment-status"),
    path("supply/locations/", views.SupplyLocationsView.as_view(), name="supply-locations"),
    path("supply/hubs/<uuid:hub_id>/inventory/", views.HubInventoryView.as_view(), name="hub-inventory"),
]
