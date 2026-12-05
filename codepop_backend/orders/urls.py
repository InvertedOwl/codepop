from django.urls import path

from . import views

urlpatterns = [
    path("stores/", views.NearbyStoresView.as_view(), name="stores-nearby"),
    path("orders/", views.OrdersView.as_view(), name="orders"),
    path("me/orders/", views.MyOrdersView.as_view(), name="me-orders"),
    path("users/<uuid:user_id>/orders/", views.UserOrdersView.as_view(), name="user-orders"),
    path("orders/<uuid:order_id>/", views.OrderDetailView.as_view(), name="order-detail"),
    path("orders/<uuid:order_id>/location/", views.OrderLocationView.as_view(), name="order-location"),
    path("orders/<uuid:order_id>/payments/", views.OrderPaymentsView.as_view(), name="order-payments"),
    path("revenue/", views.RevenueReportView.as_view(), name="revenue-report"),
    path("order-stats/", views.OrderStatsView.as_view(), name="order-stats"),
    path("stores/<uuid:store_id>/orders/", views.StoreOrdersView.as_view(), name="store-orders"),
    path("stores/<uuid:store_id>/expenses/", views.StoreExpensesView.as_view(), name="store-expenses"),
    path("stores/<uuid:store_id>/pickup-devices/", views.PickupDevicesView.as_view(), name="pickup-devices"),
    path("stores/<uuid:store_id>/pickup/", views.PickupView.as_view(), name="pickup"),
    path("payments/confirm/", views.ConfirmPaymentView.as_view(), name="payments-confirm"),
    path("payments/webhook/", views.PaymentWebhookView.as_view(), name="payments-webhook"),
    path("dev/fake-payments/<str:processor_payment_id>/", views.FakePaymentView.as_view(), name="dev-fake-payment"),
]
