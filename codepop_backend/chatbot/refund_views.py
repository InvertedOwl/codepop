"""Refund and Remake API (LLD RequestRefund, GetRefundRequests, ReviewRefund, RequestRemake). Owned by Dev E.

Kept apart from views.py the same way refunds.py and remakes.py are kept apart from services.py.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import caller_of, valid

from . import refunds, remakes


class RequestRefundSerializer(serializers.Serializer):
    orderId = serializers.UUIDField()
    reason = serializers.CharField(allow_blank=True, trim_whitespace=False)  # 1-500 characters (service)
    pickupCode = serializers.CharField(required=False, max_length=32)  # guests
    ticketId = serializers.UUIDField(required=False)  # the chat conversation it came from


class RefundRequestsQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    status = serializers.CharField(required=False)  # requested (default), approved, denied, completed, all


class ReviewRefundSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    notes = serializers.CharField(required=False, allow_blank=True)  # needed to deny; at most 500 characters


class RequestRemakeSerializer(serializers.Serializer):
    orderId = serializers.UUIDField()
    reason = serializers.CharField(allow_blank=True, trim_whitespace=False)  # 1-500 characters (service)
    orderItemIds = serializers.ListField(child=serializers.UUIDField(), required=False)  # default: every item
    startMethod = serializers.CharField(required=False)  # default: start_button
    scheduledReadyTime = serializers.DateTimeField(required=False)
    pickupCode = serializers.CharField(required=False, max_length=32)  # guests
    ticketId = serializers.UUIDField(required=False)  # the chat conversation it came from


class RefundRequestsView(APIView):
    """GET: GetRefundRequests, for managers and admins. Without storeId: every store the caller covers.

    POST: RequestRefund, for the customer who placed the order (guests send its pickupCode). Returns 201 with
    the request, or 200 with `result: "remake_offered"` when the drinks are already being made."""

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == "GET" else [AllowAny()]

    @extend_schema(parameters=[RefundRequestsQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(RefundRequestsQuerySerializer, request, request.query_params)
        requests = refunds.get_refund_requests(
            caller_of(request), store_id=q.get("storeId"), status=q.get("status") or "requested"
        )
        return Response({"requests": requests})

    @extend_schema(request=RequestRefundSerializer, responses={200: OpenApiTypes.OBJECT, 201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(RequestRefundSerializer, request)
        result = refunds.request_refund(
            caller_of(request),
            data["orderId"],
            data["reason"],
            pickup_code=data.get("pickupCode"),
            ticket_id=data.get("ticketId"),
        )
        created = result["result"] == "requested"
        return Response(result, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ReviewRefundView(APIView):
    """ReviewRefund: approve or deny the refund request for an order. Notes are sent to the customer."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=ReviewRefundSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, order_id):
        data = valid(ReviewRefundSerializer, request)
        result = refunds.review_refund(caller_of(request), order_id, data["approve"], data.get("notes"))
        return Response(result)


class RemakeRequestsView(APIView):
    """RequestRemake: a picked-up order is made again for free at the same store. Guests send the pickupCode.

    Returns 201 with the new order, or 200 with `result: "refund_offered"` when the order hasn't started yet."""

    permission_classes = [AllowAny]

    @extend_schema(request=RequestRemakeSerializer, responses={200: OpenApiTypes.OBJECT, 201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(RequestRemakeSerializer, request)
        result = remakes.request_remake(
            caller_of(request),
            data["orderId"],
            data["reason"],
            order_item_ids=data.get("orderItemIds"),
            start_method=data.get("startMethod") or "start_button",
            scheduled_ready_time=data.get("scheduledReadyTime"),
            pickup_code=data.get("pickupCode"),
            ticket_id=data.get("ticketId"),
        )
        created = result["result"] == "created"
        return Response(result, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
