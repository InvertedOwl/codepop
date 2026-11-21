"""Test helpers for maintenance. common/testing.py is frozen, so they go here."""

import csv
import io
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from common.testing import make_user
from maintenance.models import DEFAULT_MAX_SERVICE_INTERVAL, Machine, MachineStatusLog, MaintenanceSchedule
from maintenance.services import MAINTENANCE_CSV_HEADER
from users import roles
from users.models import StaffAssignment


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


def make_staff(store, username="repair", role=roles.REPAIR_STAFF):
    """Make a staff user assigned to the store (repair staff by default)."""
    user = make_user(store, username=username, role=role)
    StaffAssignment(user=user, store=store).save()
    return user


def maintenance_csv(rows, *, header=MAINTENANCE_CSV_HEADER, name="machines.csv"):
    """An uploaded maintenance CSV. `rows` are (store_address, machine_type, operational_date, status_date, status)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return SimpleUploadedFile(name, out.getvalue().encode(), content_type="text/csv")
