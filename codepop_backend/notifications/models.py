"""Notification tables (LLD > Database tables: notification, notificationIngredient, pushDevice).

The LLD lists these under User Management; they live in their own app so `users` does not depend on
orders, catalog and maintenance (ADR 005). Table and column names are exactly the LLD's. Owned by Dev F.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import SyncedModel

NOTIFICATION_TYPES = ("order_update", "pickup_reminder", "low_stock", "machine_warning", "promotional", "other")
ALERT_KINDS = ("warning_expiring", "service_upcoming", "service_overdue")
PLATFORMS = ("ios", "android", "web")
MAX_DEVICE_TOKEN_LENGTH = 4096


class Notification(SyncedModel):
    """LLD notification: one message to one user, or to a guest's order (user null, found by order)."""

    TYPES = [(t, t.replace("_", " ").capitalize()) for t in NOTIFICATION_TYPES]
    ALERT_KIND_CHOICES = [(k, k.replace("_", " ").capitalize()) for k in ALERT_KINDS]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="notifications"
    )
    store = models.ForeignKey("users.Store", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    inventory = models.ForeignKey(
        "catalog.Inventory", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    machine = models.ForeignKey(
        "maintenance.Machine", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # A QR code is sent in at most one notification (LLD), hence one-to-one.
    qr_code = models.OneToOneField("orders.QRCode", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    message = models.TextField()
    type = models.CharField(max_length=16, choices=TYPES)
    alert_kind = models.CharField(max_length=16, choices=ALERT_KIND_CHOICES, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "notification"
        indexes = [models.Index(fields=["user", "created_at"], name="notification_user_created_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(type__in=NOTIFICATION_TYPES), name="notification_type_valid"),
            models.CheckConstraint(
                condition=Q(alert_kind__isnull=True) | Q(alert_kind__in=ALERT_KINDS),
                name="notification_alert_kind_valid",
            ),
            # Nobody could ever read a notification with no user that isn't about an order.
            models.CheckConstraint(
                condition=Q(user__isnull=False) | Q(order__isnull=False), name="notification_user_or_order"
            ),
            models.CheckConstraint(
                condition=Q(alert_kind__isnull=True) | Q(type="machine_warning"),
                name="notification_alert_kind_machine_only",
            ),
        ]

    def __str__(self):
        return f"{self.type}: {self.message[:40]}"


class NotificationIngredient(SyncedModel):
    """LLD notificationIngredient: one ingredient a low_stock notification is about."""

    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="ingredients")
    ingredient = models.ForeignKey("catalog.Ingredient", on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "notificationIngredient"
        constraints = [
            models.UniqueConstraint(fields=["notification", "ingredient"], name="notification_ingredient_unique")
        ]


class PushDevice(SyncedModel):
    """LLD pushDevice: a Firebase Cloud Messaging token for one of a user's devices."""

    PLATFORM_CHOICES = [(p, "iOS" if p == "ios" else p.capitalize()) for p in PLATFORMS]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_devices")
    device_token = models.TextField(unique=True)
    platform = models.CharField(max_length=7, choices=PLATFORM_CHOICES)
    created_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "pushDevice"
        constraints = [models.CheckConstraint(condition=Q(platform__in=PLATFORMS), name="push_device_platform_valid")]

    def __str__(self):
        return f"{self.platform} device"
