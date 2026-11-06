from django.urls import path

from . import views

urlpatterns = [
    path("stores/", views.NearbyStoresView.as_view(), name="stores-nearby"),
    path("orders/", views.OrdersView.as_view(), name="orders"),
    path("me/orders/", views.MyOrdersView.as_view(), name="me-orders"),
    path("orders/<uuid:order_id>/", views.OrderDetailView.as_view(), name="order-detail"),
    path("orders/<uuid:order_id>/payments/", views.OrderPaymentsView.as_view(), name="order-payments"),
    path("payments/confirm/", views.ConfirmPaymentView.as_view(), name="payments-confirm"),
    path("payments/webhook/", views.PaymentWebhookView.as_view(), name="payments-webhook"),
    path("dev/fake-payments/<str:processor_payment_id>/", views.FakePaymentView.as_view(), name="dev-fake-payment"),
]
