"""Routes for the `maintenance` app. The root urls.py already mounts this file under /api/v1/."""

from django.urls import path

from . import views

urlpatterns = [
    path("machines/", views.MachinesView.as_view(), name="machines"),
    path("machines/<uuid:machine_id>/status/", views.MachineStatusView.as_view(), name="machine-status"),
    path("machines/<uuid:machine_id>/retire/", views.RetireMachineView.as_view(), name="machine-retire"),
    path("maintenance/visits/", views.VisitsView.as_view(), name="maintenance-visits"),
    path(
        "maintenance/visits/<uuid:visit_id>/cancel/", views.CancelVisitView.as_view(), name="maintenance-visit-cancel"
    ),
    path("maintenance/imports/", views.MaintenanceImportsView.as_view(), name="maintenance-imports"),
    path("maintenance/repair-route/", views.RepairRouteView.as_view(), name="maintenance-repair-route"),
]
