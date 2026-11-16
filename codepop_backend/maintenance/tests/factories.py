"""Test helpers for maintenance. common/testing.py is frozen, so they go here."""

from datetime import date

from django.utils import timezone

from maintenance.models import DEFAULT_MAX_SERVICE_INTERVAL, Machine, MachineStatusLog, MaintenanceSchedule


def make_machine(store, machine_type="soda_dispenser", status=Machine.NORMAL, **extra):
    """Make a machine at the store. Any field can be changed with extra."""
    now = timezone.now()
    extra.setdefault("status_recorded_at", now)
    extra.setdefault("operational_since", date(2025, 1, 1))
    extra.setdefault("service_due_by", now + DEFAULT_MAX_SERVICE_INTERVAL)
    machine = Machine(store=store, machine_type=machine_type, status=status, **extra)
    machine.save()
    return machine


def make_visit(machine, **extra):
    """Make an open visit for the machine, scheduled for today."""
    extra.setdefault("scheduled_date", timezone.localdate())
    visit = MaintenanceSchedule(machine=machine, **extra)
    visit.save()
    return visit


def make_status_log(machine, new_status=Machine.NORMAL, source=MachineStatusLog.MACHINE, **extra):
    """Make a status log row for the machine."""
    log = MachineStatusLog(machine=machine, new_status=new_status, source=source, **extra)
    log.save()
    return log
