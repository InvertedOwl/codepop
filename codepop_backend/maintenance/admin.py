from django.contrib import admin

from .models import Machine


@admin.register(Machine)
class MachineAdmin(admin.ModelAdmin):
    list_display = ("machine_type", "store", "status", "is_shut_down", "service_due_by", "is_active")
    list_filter = ("status", "is_active", "is_shut_down")
