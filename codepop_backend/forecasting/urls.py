"""Routes for the `forecasting` app. The root urls.py already mounts this file under /api/v1/."""

from django.urls import path

from . import views

urlpatterns = [
    path("forecasting/supply-usage-imports/", views.SupplyUsageImportsView.as_view(), name="supply-usage-imports"),
    path("forecasting/forecast-runs/", views.ForecastRunsView.as_view(), name="forecast-runs"),
    path("forecasting/forecasts/", views.ForecastsView.as_view(), name="forecasts"),
    path("forecasting/supply-schedules/", views.SupplySchedulesView.as_view(), name="supply-schedules"),
    path(
        "forecasting/supply-schedules/<uuid:schedule_id>/",
        views.SupplyScheduleDetailView.as_view(),
        name="supply-schedule-detail",
    ),
]
