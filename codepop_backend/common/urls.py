"""Routes for the common app: the sync engine's node-to-node endpoints."""

from django.urls import path

from . import views

urlpatterns = [
    path("sync/batch/", views.sync_batch, name="sync-batch"),
    path("sync/query/", views.sync_query, name="sync-query"),
]
