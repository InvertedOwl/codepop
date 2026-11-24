"""Read-only Django admin pages for the sync engine and the audit log (browse at /admin/)."""

from django.contrib import admin

from .models import AuditLog, SyncBulkChange, SyncHeldChange, SyncOutbox, SyncPeerState, SyncTombstone


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SyncOutbox)
class SyncOutboxAdmin(ReadOnlyAdmin):
    list_display = ("sequence", "operation", "entity_type", "entity_id", "version", "created_at")
    list_filter = ("operation", "entity_type")
    search_fields = ("entity_id",)


@admin.register(SyncTombstone)
class SyncTombstoneAdmin(ReadOnlyAdmin):
    list_display = ("entity_type", "entity_id", "version", "deleted_at")
    list_filter = ("entity_type",)


@admin.register(SyncPeerState)
class SyncPeerStateAdmin(ReadOnlyAdmin):
    list_display = ("peer_node", "last_acked_sequence", "last_contact_at")


@admin.register(SyncHeldChange)
class SyncHeldChangeAdmin(ReadOnlyAdmin):
    list_display = ("received_at", "__str__", "from_node", "attempts", "error")


@admin.register(SyncBulkChange)
class SyncBulkChangeAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "entity_type", "operation", "__str__")


@admin.register(AuditLog)
class AuditLogAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "action", "entity_type", "entity_id", "user", "store")
    list_filter = ("action", "entity_type")
