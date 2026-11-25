"""Routes for the notifications app. The root urls.py mounts this file under /api/v1/."""

from django.urls import path

from . import views

urlpatterns = [
    path("me/notifications/", views.NotificationsView.as_view(), name="me-notifications"),
    path("me/notifications/read/", views.MarkReadView.as_view(), name="me-notifications-read"),
    path("me/push-devices/", views.PushDevicesView.as_view(), name="me-push-devices"),
    path("notifications/order/", views.OrderNotificationsView.as_view(), name="order-notifications"),
]
