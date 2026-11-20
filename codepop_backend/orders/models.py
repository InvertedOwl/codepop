"""Order Management Module tables (LLD > Orders and Payments, Pickup)."""

from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from common.models import SyncedModel
from common.money import MoneyField


class OrderStatus:
    SCHEDULED = "scheduled"
    WAITING_TO_START = "waiting_to_start"
    IN_PROGRESS = "in_progress"
    READY = "ready"
    PICKED_UP = "picked_up"
    THROWN_OUT = "thrown_out"
    CANCELED = "canceled"
    ALL = [SCHEDULED, WAITING_TO_START, IN_PROGRESS, READY, PICKED_UP, THROWN_OUT, CANCELED]
    STARTED = [IN_PROGRESS, READY, PICKED_UP, THROWN_OUT]
    ACTIVE = [SCHEDULED, WAITING_TO_START, IN_PROGRESS, READY]  # GetStoreOrders' default
    FINISHED = [PICKED_UP, THROWN_OUT, CANCELED]

    # LLD Order Management Module status table. No other transitions are allowed.
    TRANSITIONS = {
        SCHEDULED: {WAITING_TO_START, CANCELED},
        WAITING_TO_START: {IN_PROGRESS, CANCELED},
        IN_PROGRESS: {READY},
        READY: {PICKED_UP, THROWN_OUT},
        PICKED_UP: set(),
        THROWN_OUT: set(),
        CANCELED: set(),
    }


class StartMethod:
    START_BUTTON = "start_button"
    SCHEDULED_TIME = "scheduled_time"
    GEOLOCATION = "geolocation"
    ALL = [START_BUTTON, SCHEDULED_TIME, GEOLOCATION]


class Order(SyncedModel):
    """LLD orderTable (`order` is reserved in PostgreSQL)."""

    user = models.ForeignKey("users.User", on_delete=models.PROTECT, null=True, blank=True, related_name="orders")
    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(max_length=16, choices=[(s, s) for s in OrderStatus.ALL])
    start_method = models.CharField(max_length=14, choices=[(s, s) for s in StartMethod.ALL])
    scheduled_ready_time = models.DateTimeField(null=True, blank=True)
    pickup_code = models.CharField(max_length=8)
    # Kept after pickup as history. The composite (store_id, cooler_id) FK is raw SQL (migration 0003).
    cooler = models.ForeignKey("PickupCooler", on_delete=models.PROTECT, null=True, blank=True, related_name="orders")
    tax_amount = MoneyField(default=0)
    total_price = MoneyField()
    original_order = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="remakes")
    created_at = models.DateTimeField(default=timezone.now)
    started_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "orderTable"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["store", "status"], name="order_store_status"),
            models.Index(fields=["store", "created_at"], name="order_store_created"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(status__in=OrderStatus.ALL), name="order_status_valid"),
            models.CheckConstraint(condition=Q(start_method__in=StartMethod.ALL), name="order_start_method_valid"),
            models.CheckConstraint(
                condition=(Q(start_method="scheduled_time") & Q(scheduled_ready_time__isnull=False))
                | (~Q(start_method="scheduled_time") & Q(scheduled_ready_time__isnull=True)),
                name="order_scheduled_time_iff_scheduled",
            ),
            models.CheckConstraint(condition=Q(tax_amount__gte=0), name="order_tax_nonnegative"),
            models.CheckConstraint(condition=Q(total_price__gte=0), name="order_total_nonnegative"),
            models.CheckConstraint(condition=Q(tax_amount__lte=F("total_price")), name="order_tax_le_total"),
            models.CheckConstraint(condition=~Q(original_order=F("id")), name="order_not_own_original"),
            models.CheckConstraint(
                condition=Q(started_at__isnull=True) | Q(started_at__gte=F("created_at")),
                name="order_started_after_created",
            ),
            models.CheckConstraint(
                condition=Q(ready_at__isnull=True) | Q(ready_at__gte=F("started_at")), name="order_ready_after_started"
            ),
            models.CheckConstraint(
                condition=Q(picked_up_at__isnull=True) | Q(picked_up_at__gte=F("ready_at")),
                name="order_picked_after_ready",
            ),
            models.CheckConstraint(
                condition=(Q(started_at__isnull=False) & Q(status__in=OrderStatus.STARTED))
                | (Q(started_at__isnull=True) & ~Q(status__in=OrderStatus.STARTED)),
                name="order_started_at_matches_status",
            ),
            models.CheckConstraint(
                condition=(Q(ready_at__isnull=False) & Q(status__in=["ready", "picked_up", "thrown_out"]))
                | (Q(ready_at__isnull=True) & ~Q(status__in=["ready", "picked_up", "thrown_out"])),
                name="order_ready_at_matches_status",
            ),
            models.CheckConstraint(
                condition=(Q(picked_up_at__isnull=False) & Q(status="picked_up"))
                | (Q(picked_up_at__isnull=True) & ~Q(status="picked_up")),
                name="order_picked_up_at_matches_status",
            ),
            models.CheckConstraint(
                condition=Q(original_order__isnull=True) | Q(total_price=0), name="order_remake_is_free"
            ),
            models.CheckConstraint(
                condition=Q(cooler_id__isnull=True) | Q(status__in=["ready", "picked_up", "thrown_out"]),
                name="order_cooler_only_when_ready",
            ),
            models.UniqueConstraint(
                fields=["store", "pickup_code"],
                condition=~Q(status__in=OrderStatus.FINISHED),
                name="order_active_pickup_code_unique",
            ),
            models.UniqueConstraint(fields=["store", "id"], name="order_store_id_unique"),
        ]

    def __str__(self):
        return f"Order {self.id} ({self.status})"


class OrderItem(SyncedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    drink = models.ForeignKey("catalog.Drink", on_delete=models.PROTECT, related_name="+")
    quantity = models.SmallIntegerField()
    unit_price = MoneyField()

    class Meta:
        db_table = "orderItem"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="order_item_quantity_positive"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="order_item_price_nonnegative"),
        ]


class Payment(SyncedModel):
    CARD, LOYALTY_POINTS = "card", "loyalty_points"
    QUEUED, PENDING, SUCCESSFUL, FAILED = "queued", "pending", "successful", "failed"

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    user = models.ForeignKey("users.User", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    amount = MoneyField()
    payment_method = models.CharField(max_length=14, choices=[(CARD, CARD), (LOYALTY_POINTS, LOYALTY_POINTS)])
    processor_payment_id = models.CharField(max_length=255, null=True, blank=True, unique=True)
    payment_status = models.CharField(max_length=10, choices=[(s, s) for s in (QUEUED, PENDING, SUCCESSFUL, FAILED)])
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "payment"
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="payment_amount_positive"),
            models.CheckConstraint(
                condition=Q(payment_method__in=["card", "loyalty_points"]), name="payment_method_valid"
            ),
            models.CheckConstraint(
                condition=Q(payment_status__in=["queued", "pending", "successful", "failed"]),
                name="payment_status_valid",
            ),
            models.CheckConstraint(
                condition=Q(payment_method="card") | Q(processor_payment_id__isnull=True),
                name="payment_points_have_no_processor_id",
            ),
            models.CheckConstraint(
                condition=~Q(payment_method="card")
                | Q(payment_status__in=["queued", "failed"])
                | Q(processor_payment_id__isnull=False),
                name="payment_card_has_processor_id",
            ),
        ]


class Refund(SyncedModel):
    REQUESTED, APPROVED, DENIED, COMPLETED = "requested", "approved", "denied", "completed"

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    support_ticket_id = models.UUIDField(null=True, blank=True)  # no DB FK (store-local ticket elsewhere)
    amount = MoneyField()
    status = models.CharField(max_length=9, choices=[(s, s) for s in (REQUESTED, APPROVED, DENIED, COMPLETED)])
    processor_refund_id = models.CharField(max_length=255, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "refund"
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="refund_amount_positive"),
            models.CheckConstraint(
                condition=Q(status__in=["requested", "approved", "denied", "completed"]), name="refund_status_valid"
            ),
            models.CheckConstraint(
                condition=(Q(status="completed") & Q(completed_at__isnull=False))
                | (~Q(status="completed") & Q(completed_at__isnull=True)),
                name="refund_completed_at_iff_completed",
            ),
        ]


class Revenue(SyncedModel):
    """Daily revenue per store. Filled by CalculateDailyRevenue() in Sprint 2."""

    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="+")
    date = models.DateField()  # store-local date
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2)
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2)
    expense_amount = models.DecimalField(max_digits=12, decimal_places=2)
    net_amount = models.GeneratedField(
        expression=F("gross_amount") - F("refund_amount") - F("expense_amount"),
        output_field=models.DecimalField(max_digits=12, decimal_places=2),
        db_persist=True,
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "revenue"
        constraints = [
            models.UniqueConstraint(fields=["store", "date"], name="revenue_store_date_unique"),
            models.CheckConstraint(
                condition=Q(gross_amount__gte=0) & Q(refund_amount__gte=0) & Q(expense_amount__gte=0),
                name="revenue_amounts_nonnegative",
            ),
        ]


class StoreExpense(SyncedModel):
    """LLD storeExpense. Never edited or deleted: a mistake is fixed with a correcting (negative) expense."""

    SUPPLIES, REPAIR, OTHER = "supplies", "repair", "other"
    CATEGORIES = [SUPPLIES, REPAIR, OTHER]

    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="+")
    category = models.CharField(max_length=8, choices=[(c, c) for c in CATEGORIES])
    amount = MoneyField()  # negative only for a correction
    description = models.TextField()
    date = models.DateField()  # store-local date, like revenue.date
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "storeExpense"
        indexes = [models.Index(fields=["store", "date"], name="store_expense_store_date")]
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=["supplies", "repair", "other"]), name="expense_category_valid"
            ),
        ]


class CoolerStatus:
    EMPTY = "empty"
    IN_USE = "in_use"
    OUT_OF_SERVICE = "out_of_service"
    ALL = [EMPTY, IN_USE, OUT_OF_SERVICE]


class PickupCooler(SyncedModel):
    """LLD pickupCooler. `current_order` and `Order.cooler` reference each other; both are set in one
    transaction. The composite (store_id, current_order_id) FK is raw SQL (migration 0003)."""

    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, related_name="coolers")
    cooler_number = models.SmallIntegerField()
    status = models.CharField(max_length=14, choices=[(s, s) for s in CoolerStatus.ALL], default=CoolerStatus.EMPTY)
    # LLD: RESTRICT, since SET NULL would break the status check. Cleared by the application on pickup.
    current_order = models.OneToOneField(
        Order, on_delete=models.PROTECT, null=True, blank=True, related_name="current_cooler"
    )
    occupied_since = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "pickupCooler"
        ordering = ["store", "cooler_number"]
        constraints = [
            models.CheckConstraint(condition=Q(cooler_number__gt=0), name="cooler_number_positive"),
            models.CheckConstraint(condition=Q(status__in=CoolerStatus.ALL), name="cooler_status_valid"),
            models.CheckConstraint(
                condition=(Q(status="in_use") & Q(current_order__isnull=False))
                | (~Q(status="in_use") & Q(current_order__isnull=True)),
                name="cooler_in_use_iff_has_order",
            ),
            models.CheckConstraint(
                condition=(Q(current_order__isnull=True) & Q(occupied_since__isnull=True))
                | (Q(current_order__isnull=False) & Q(occupied_since__isnull=False)),
                name="cooler_occupied_since_iff_has_order",
            ),
            models.UniqueConstraint(fields=["store", "cooler_number"], name="cooler_store_number_unique"),
            models.UniqueConstraint(fields=["store", "id"], name="cooler_store_id_unique"),
        ]

    def __str__(self):
        return f"Cooler {self.cooler_number} ({self.status})"


class QRCode(SyncedModel):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="qr_code")
    qr_code_data = models.TextField()
    used_at = models.DateTimeField(null=True, blank=True)
    expiration_time = models.DateTimeField()

    class Meta:
        db_table = "qrCode"
