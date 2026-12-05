"""Order Management API."""

from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import caller_of, valid
from common.errors import NotFound
from common.providers.payments import get_payment_provider

from . import serializers as s
from . import services


class NearbyStoresView(APIView):
    """GetNearbyStores. Without a location, every active store sorted by name."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[s.NearbyQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.NearbyQuerySerializer, request, request.query_params)
        stores = services.get_nearby_stores(q.get("latitude"), q.get("longitude"), q["limit"])
        return Response({"stores": stores})


class OrdersView(APIView):
    """CreateOrder (anyone). Guests keep the returned pickupCode to look the order up later."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.CreateOrderSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.CreateOrderSerializer, request)
        order = services.create_order(
            caller_of(request),
            store_id=data["storeId"],
            items=[(i["drinkId"], i["quantity"]) for i in data["items"]],
            start_method=data["startMethod"],
            scheduled_ready_time=data.get("scheduledReadyTime"),
        )
        return Response(services.order_to_dict(order, include_code=True), status=status.HTTP_201_CREATED)


class MyOrdersView(APIView):
    """GetOrderHistory for the signed-in user, from each of their known stores."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(services.get_order_history(request.user, request.user.id))


class UserOrdersView(APIView):
    """GetOrderHistory for another user: an admin for the user's store, or a super_admin."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, user_id):
        return Response(services.get_order_history(request.user, user_id))


class OrderDetailView(APIView):
    """GetOrderInfo (GET) and UpdateOrder (PATCH). Guests pass their pickup code."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[OpenApiParameter("pickupCode", str, required=False)], responses=OpenApiTypes.OBJECT)
    def get(self, request, order_id):
        return Response(services.get_order_info(caller_of(request), order_id, request.query_params.get("pickupCode")))

    @extend_schema(request=s.UpdateOrderSerializer, responses=OpenApiTypes.OBJECT)
    def patch(self, request, order_id):
        data = valid(s.UpdateOrderSerializer, request)
        order = services.update_order(
            caller_of(request),
            order_id,
            status=data.get("status"),
            add_items=[(i["drinkId"], i["quantity"]) for i in data.get("addItems", [])],
            remove_items=data.get("removeItems"),
            start_method=data.get("startMethod"),
            scheduled_ready_time=data.get("scheduledReadyTime"),
            cooler_id=data.get("coolerId"),
            pickup_code=data.get("pickupCode"),
        )
        return Response(order)


class OrderLocationView(APIView):
    """ReportUserLocation. The location is only used to decide whether to start the order; it is never stored."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.ReportLocationSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, order_id):
        data = valid(s.ReportLocationSerializer, request)
        result = services.report_user_location(
            caller_of(request), order_id, data["latitude"], data["longitude"], data.get("pickupCode")
        )
        return Response(result)


class OrderPaymentsView(APIView):
    """StartCardPayment. Returns the client secret for the checkout sheet: 201 for a new payment, 200 when the
    payer's unfinished payment is handed back to finish."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.StartPaymentSerializer, responses={200: OpenApiTypes.OBJECT, 201: OpenApiTypes.OBJECT})
    def post(self, request, order_id):
        data = valid(s.StartPaymentSerializer, request)
        result = services.start_card_payment(caller_of(request), order_id, data.get("amount"), data.get("pickupCode"))
        body = {
            "payment": s.payment_to_dict(result["payment"]),
            "clientSecret": result["clientSecret"],
            "amountOwed": result["amountOwed"],
            "provider": result["provider"],
            "resumed": result["resumed"],
        }
        return Response(body, status=status.HTTP_200_OK if result["resumed"] else status.HTTP_201_CREATED)


class ConfirmPaymentView(APIView):
    """ConfirmCardPayment, called by the app after checkout. The status is always re-read from the processor."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.ConfirmPaymentSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.ConfirmPaymentSerializer, request)
        result = services.confirm_card_payment(data["processorPaymentId"])
        return Response({"payment": s.payment_to_dict(result["payment"]), "isPaidInFull": result["isPaidInFull"]})


class PickupDevicesView(APIView):
    """Sets up this device as the store's pickup cooler (manager, admin, or super_admin)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={201: OpenApiTypes.OBJECT})
    def post(self, request, store_id):
        result = services.issue_pickup_device_token(caller_of(request), store_id)
        return Response(result, status=status.HTTP_201_CREATED)


class PickupView(APIView):
    """VerifyPickupCode, from the cooler's touchscreen or QR reader. The device sends its pickup device token in
    the body; there is no user login."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=s.VerifyPickupSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, store_id):
        data = valid(s.VerifyPickupSerializer, request)
        caller = services.store_system_for_device(data["deviceToken"], store_id)
        return Response(services.verify_pickup_code(caller, store_id, data["pickupCode"]))


class PaymentWebhookView(APIView):
    """Processor webhook (Stripe). The signature is checked by the provider adapter."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(exclude=True)
    def post(self, request):
        event = get_payment_provider().parse_webhook(request.body, request.headers.get("Stripe-Signature", ""))
        try:
            if event.get("refund_id"):  # refund.created / refund.updated / refund.failed
                services.confirm_processor_refund(event["refund_id"])
            elif event["type"].startswith("payment_intent.") and event["intent_id"]:
                services.confirm_card_payment(event["intent_id"])
        except NotFound:
            pass  # a payment or refund this node didn't create; acknowledge so Stripe stops retrying
        return Response({"received": True})


class FakePaymentView(APIView):
    """DEVELOPMENT ONLY (PAYMENT_PROVIDER=fake): act as the customer on the checkout sheet."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.FakeOutcomeSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, processor_payment_id):
        if settings.PAYMENT_PROVIDER != "fake":
            raise NotFound("Not available.")
        data = valid(s.FakeOutcomeSerializer, request)
        result = services.simulate_fake_payment(processor_payment_id, data["outcome"])
        return Response({"payment": s.payment_to_dict(result["payment"]), "isPaidInFull": result["isPaidInFull"]})


class RevenueReportView(APIView):
    """GetRevenueReport. Without storeId: the caller's stores, or every store for a super_admin."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.RevenueQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.RevenueQuerySerializer, request, request.query_params)
        report = services.get_revenue_report(
            caller_of(request), q["startDate"], q["endDate"], store_id=q.get("storeId"), group_by=q["groupBy"]
        )
        return Response(report)


class StoreExpensesView(APIView):
    """GetStoreExpenses (GET) and AddStoreExpense (POST)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.ExpenseQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request, store_id):
        q = valid(s.ExpenseQuerySerializer, request, request.query_params)
        expenses = services.get_store_expenses(
            caller_of(request), store_id, q["startDate"], q["endDate"], q.get("category")
        )
        return Response(expenses)

    @extend_schema(request=s.AddExpenseSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request, store_id):
        data = valid(s.AddExpenseSerializer, request)
        expense = services.add_store_expense(caller_of(request), store_id, **data)
        return Response(expense, status=status.HTTP_201_CREATED)


class StoreOrdersView(APIView):
    """GetStoreOrders, plus the store's coolers for the dashboard's cooler grid."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.StoreOrdersQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request, store_id):
        q = valid(s.StoreOrdersQuerySerializer, request, request.query_params)
        result = services.get_store_orders(
            caller_of(request),
            store_id,
            statuses=q.get("statuses"),
            start_date=q.get("startDate"),
            end_date=q.get("endDate"),
            before=q.get("before"),
            limit=q["limit"],
        )
        return Response(result)


class OrderStatsView(APIView):
    """GetOrderStats. Without storeId: the caller's stores, or every store for a super_admin."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.OrderStatsQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.OrderStatsQuerySerializer, request, request.query_params)
        stats = services.get_order_stats(
            caller_of(request), q["startDate"], q["endDate"], store_id=q.get("storeId"), group_by=q["groupBy"]
        )
        return Response(stats)
