"""Routes for the `forecasting` app. The root urls.py already mounts this file under /api/v1/."""

from django.urls import path

from . import views

urlpatterns = [
    path("forecasting/supply-usage-imports/", views.SupplyUsageImportsView.as_view(), name="supply-usage-imports"),
]
