from rest_framework import serializers

from .models import OrderStatus, StartMethod


class NearbyQuerySerializer(serializers.Serializer):
    latitude = serializers.FloatField(required=False, min_value=-90, max_value=90)
    longitude = serializers.FloatField(required=False, min_value=-180, max_value=180)
    limit = serializers.IntegerField(required=False, default=10, min_value=1, max_value=50)


class OrderItemInSerializer(serializers.Serializer):
    drinkId = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=20)


class CreateOrderSerializer(serializers.Serializer):
    storeId = serializers.UUIDField()
    items = OrderItemInSerializer(many=True, allow_empty=False)
    startMethod = serializers.ChoiceField(choices=StartMethod.ALL)
    scheduledReadyTime = serializers.DateTimeField(required=False, allow_null=True)


class UpdateOrderSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=OrderStatus.ALL, required=False)
    addItems = OrderItemInSerializer(many=True, required=False)
    removeItems = serializers.ListField(child=serializers.UUIDField(), required=False)
    startMethod = serializers.ChoiceField(choices=StartMethod.ALL, required=False)
    scheduledReadyTime = serializers.DateTimeField(required=False, allow_null=True)
    pickupCode = serializers.CharField(required=False, max_length=8)


class StartPaymentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    pickupCode = serializers.CharField(required=False, max_length=8)


class ConfirmPaymentSerializer(serializers.Serializer):
    processorPaymentId = serializers.CharField(max_length=255)


class FakeOutcomeSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["succeed", "decline", "processing"])


def payment_to_dict(payment):
    return {
        "id": payment.id,
        "orderId": payment.order_id,
        "amount": payment.amount,
        "paymentMethod": payment.payment_method,
        "paymentStatus": payment.payment_status,
        "processorPaymentId": payment.processor_payment_id,
        "createdAt": payment.created_at,
    }
