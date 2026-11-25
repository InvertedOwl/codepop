from django.contrib import admin

from .models import ChatMessage, SupportTicket


class ChatMessageInline(admin.TabularInline):
    model = ChatMessage
    extra = 0
    fields = ("sender", "sender_user", "message", "created_at")
    readonly_fields = ("created_at",)


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ("type", "status", "store", "user", "order_id", "created_at", "resolved_at")
    list_filter = ("type", "status")
    inlines = [ChatMessageInline]
