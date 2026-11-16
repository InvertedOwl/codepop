from django.contrib import admin

from .models import Machine, MachineStatusLog, MaintenanceSchedule


@admin.register(Machine)
class MachineAdmin(admin.ModelAdmin):
    list_display = ("machine_type", "store", "status", "is_shut_down", "service_due_by", "is_active")
    list_filter = ("status", "is_active", "is_shut_down")


@admin.register(MaintenanceSchedule)
class MaintenanceScheduleAdmin(admin.ModelAdmin):
    list_display = ("machine", "scheduled_date", "assigned_to", "completed_at", "canceled_at")


@admin.register(MachineStatusLog)
class MachineStatusLogAdmin(admin.ModelAdmin):
    list_display = ("machine", "previous_status", "new_status", "source", "created_at")
    list_filter = ("source", "new_status")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
