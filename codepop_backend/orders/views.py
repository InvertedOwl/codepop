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
from .models import Order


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
    """The signed-in user's orders at this store node (GetOrderHistory, local part)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        # TODO(Sprint 2): query every "known store" node and merge (LLD User Management notes).
        orders = Order.objects.filter(user=request.user).select_related("store")[:50]
        return Response({"orders": [services.order_to_dict(o, include_code=True) for o in orders]})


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
            pickup_code=data.get("pickupCode"),
        )
        return Response(order)


class OrderPaymentsView(APIView):
    """StartCardPayment. Returns the client secret for the checkout sheet."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.StartPaymentSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request, order_id):
        data = valid(s.StartPaymentSerializer, request)
        result = services.start_card_payment(caller_of(request), order_id, data.get("amount"), data.get("pickupCode"))
        body = {
            "payment": s.payment_to_dict(result["payment"]),
            "clientSecret": result["clientSecret"],
            "amountOwed": result["amountOwed"],
            "provider": result["provider"],
        }
        return Response(body, status=status.HTTP_201_CREATED)


class ConfirmPaymentView(APIView):
    """ConfirmCardPayment, called by the app after checkout. The status is always re-read from the processor."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.ConfirmPaymentSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.ConfirmPaymentSerializer, request)
        result = services.confirm_card_payment(data["processorPaymentId"])
        return Response({"payment": s.payment_to_dict(result["payment"]), "isPaidInFull": result["isPaidInFull"]})


class PaymentWebhookView(APIView):
    """Processor webhook (Stripe). The signature is checked by the provider adapter."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(exclude=True)
    def post(self, request):
        event = get_payment_provider().parse_webhook(request.body, request.headers.get("Stripe-Signature", ""))
        if event["type"].startswith("payment_intent.") and event["intent_id"]:
            try:
                services.confirm_card_payment(event["intent_id"])
            except NotFound:
                pass  # an intent this node didn't create; acknowledge so Stripe stops retrying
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
