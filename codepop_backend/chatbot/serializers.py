from rest_framework import serializers


class TicketsQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    types = serializers.CharField(required=False)  # comma-separated; checked by the service
    statuses = serializers.CharField(required=False)  # comma-separated; default open + escalated
    startDate = serializers.DateField(required=False)
    endDate = serializers.DateField(required=False)


class SendChatMessageSerializer(serializers.Serializer):
    message = serializers.CharField(allow_blank=True, trim_whitespace=False)  # 1-1,000 characters (service)
    ticketId = serializers.UUIDField(required=False)
    orderId = serializers.UUIDField(required=False)
    pickupCode = serializers.CharField(required=False, max_length=32)


class ChatConversationSerializer(serializers.Serializer):
    ticketId = serializers.UUIDField(required=False)
    orderId = serializers.UUIDField(required=False)  # guests: the order and its pickup code
    pickupCode = serializers.CharField(required=False, max_length=32)


class ResolveTicketSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)  # at most 1,000 characters (service)
