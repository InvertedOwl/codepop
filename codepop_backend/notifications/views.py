"""Notifications API (LLD GetNotifications, GetOrderNotifications, MarkNotificationRead, push devices)."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from common.api import caller_of, valid

from . import serializers as s
from . import services


class OrderNotificationsThrottle(SimpleRateThrottle):
    """LLD GetOrderNotifications: the app polls at most once every 15 seconds; extra requests are rejected."""

    scope = "order_notifications"
    rate = "4/min"

    def get_cache_key(self, request, view):
        order_id = request.data.get("orderId") if hasattr(request.data, "get") else None
        return self.cache_format % {"scope": self.scope, "ident": f"{order_id}:{self.get_ident(request)}"}


class NotificationsView(APIView):
    """GetNotifications: the signed-in user's notifications, newest first, with the unread count."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.NotificationsQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.NotificationsQuerySerializer, request, request.query_params)
        types = [t.strip() for t in q["types"].split(",") if t.strip()] if q.get("types") else None
        result = services.get_notifications(
            caller_of(request),
            unread_only=q["unreadOnly"],
            types=types,
            store_id=q.get("storeId"),
            before=q.get("before"),
            limit=q["limit"],
        )
        return Response(result)


class MarkReadView(APIView):
    """MarkNotificationRead: give notificationIds, or all=true."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=s.MarkReadSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.MarkReadSerializer, request)
        result = services.mark_notification_read(
            caller_of(request), notification_ids=data.get("notificationIds"), mark_all=data["all"]
        )
        return Response(result)


class OrderNotificationsView(APIView):
    """GetOrderNotifications: a guest order's notifications, for anyone with its order id and pickup code.

    POST so the pickup code stays out of URLs and server logs."""

    permission_classes = [AllowAny]
    throttle_classes = [OrderNotificationsThrottle]

    @extend_schema(request=s.OrderNotificationsSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.OrderNotificationsSerializer, request)
        rows = services.get_order_notifications(data["orderId"], data["pickupCode"], mark_read=data["markRead"])
        return Response({"notifications": rows})


class PushDevicesView(APIView):
    """RegisterPushDevice (POST) and RemovePushDevice (DELETE, with the token in the body)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=s.PushDeviceSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.PushDeviceSerializer, request)
        result = services.register_push_device(
            caller_of(request), device_token=data["deviceToken"], platform=data["platform"]
        )
        return Response(result)

    @extend_schema(request=s.RemovePushDeviceSerializer, responses=OpenApiTypes.OBJECT)
    def delete(self, request):
        data = valid(s.RemovePushDeviceSerializer, request)
        return Response({"removed": services.remove_push_device(caller_of(request), device_token=data["deviceToken"])})
