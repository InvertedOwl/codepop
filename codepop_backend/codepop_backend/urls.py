"""Root URLs. Every app registers its own routes in its urls.py; this file mounts them all
under /api/v1/ and should not need editing again (Phase 0 ownership split)."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

api_v1 = [
    path("", include("users.urls")),
    path("", include("catalog.urls")),
    path("", include("orders.urls")),
    path("", include("ai_recommendation.urls")),
    path("", include("chatbot.urls")),
    path("", include("maintenance.urls")),
    path("", include("forecasting.urls")),
    path("", include("notifications.urls")),
    path("", include("common.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"),
]
