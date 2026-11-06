from django.contrib import admin

from .models import Order, OrderItem, Payment, Refund


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = ("drink", "quantity", "unit_price")
    extra = 0


class PaymentInline(admin.TabularInline):
    model = Payment
    fields = ("amount", "payment_method", "payment_status", "processor_payment_id")
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "store", "user", "status", "start_method", "total_price", "created_at")
    list_filter = ("status", "store")
    inlines = [OrderItemInline, PaymentInline]


admin.site.register(Refund)
