from django.contrib import admin

from .models import Notification, NotificationIngredient, PushDevice


class NotificationIngredientInline(admin.TabularInline):
    model = NotificationIngredient
    extra = 0


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("type", "user", "store", "order", "is_read", "created_at")
    list_filter = ("type", "is_read", "alert_kind")
    inlines = [NotificationIngredientInline]


@admin.register(PushDevice)
class PushDeviceAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "created_at", "last_seen_at")
    list_filter = ("platform",)
