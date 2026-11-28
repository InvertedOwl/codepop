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
    coolerId = serializers.UUIDField(required=False)
    pickupCode = serializers.CharField(required=False, max_length=8)


class VerifyPickupSerializer(serializers.Serializer):
    pickupCode = serializers.CharField(max_length=512)  # typed code, or the scanned QR code data
    deviceToken = serializers.CharField(max_length=2048)


class ReportLocationSerializer(serializers.Serializer):
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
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


class RevenueQuerySerializer(serializers.Serializer):
    storeId = serializers.UUIDField(required=False)
    startDate = serializers.DateField()
    endDate = serializers.DateField()
    groupBy = serializers.CharField(required=False, default="day")


class ExpenseQuerySerializer(serializers.Serializer):
    startDate = serializers.DateField()
    endDate = serializers.DateField()
    category = serializers.CharField(required=False)


class AddExpenseSerializer(serializers.Serializer):
    category = serializers.CharField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    description = serializers.CharField(allow_blank=True, max_length=1000)
    date = serializers.DateField()


class StoreOrdersQuerySerializer(serializers.Serializer):
    statuses = serializers.CharField(required=False, help_text="Comma-separated, e.g. picked_up,thrown_out")
    startDate = serializers.DateField(required=False)
    endDate = serializers.DateField(required=False)
    before = serializers.DateTimeField(required=False)
    limit = serializers.IntegerField(required=False, default=50)

    def validate_statuses(self, value):
        return [s.strip() for s in value.split(",") if s.strip()]


class OrderStatsQuerySerializer(RevenueQuerySerializer):
    pass
