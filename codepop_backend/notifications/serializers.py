from rest_framework import serializers


class NotificationsQuerySerializer(serializers.Serializer):
    unreadOnly = serializers.BooleanField(required=False, default=False)
    types = serializers.CharField(required=False)  # comma-separated; checked by the service
    storeId = serializers.UUIDField(required=False)
    before = serializers.DateTimeField(required=False)
    limit = serializers.IntegerField(required=False, default=50)  # 1-200, checked by the service


class MarkReadSerializer(serializers.Serializer):
    notificationIds = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=500)
    all = serializers.BooleanField(required=False, default=False)


class OrderNotificationsSerializer(serializers.Serializer):
    orderId = serializers.UUIDField()
    pickupCode = serializers.CharField(max_length=32)
    markRead = serializers.BooleanField(required=False, default=True)


class PushDeviceSerializer(serializers.Serializer):
    deviceToken = serializers.CharField(allow_blank=True)  # length checked by the service
    platform = serializers.CharField()


class RemovePushDeviceSerializer(serializers.Serializer):
    deviceToken = serializers.CharField()
