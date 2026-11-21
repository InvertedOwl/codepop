"""Seed data for the maintenance app: machines in all seven statuses (step 50).
See common/seeding.py for the step order numbers and what earlier steps leave in `ctx`."""

from datetime import date, timedelta

from django.utils import timezone

from common import seed_data
from common.seeding import get_or_save

from . import services
from .models import DEFAULT_MAX_SERVICE_INTERVAL, Machine, MachineStatusLog

DAY = timedelta(days=1)
HOUR = timedelta(hours=1)

# One machine per status at Logan Main (Requirements "Test Data").
# (machine type, operational since, [(status, how long ago it was recorded)])
LOGAN_MAIN_MACHINES = [
    ("soda_dispenser", date(2025, 1, 15), []),  # normal
    ("syrup_pump", date(2025, 1, 15), [(Machine.WARNING, 80 * DAY)]),  # 10 days before it shuts down
    ("cream_dispenser", date(2025, 1, 15), [(Machine.ERROR, 2 * DAY)]),
    ("ice_machine", date(2025, 1, 15), [(Machine.OUT_OF_ORDER, DAY)]),
    ("soda_dispenser", date(2025, 6, 1), [(Machine.SCHEDULE_SERVICE, 3 * DAY)]),
    ("syrup_pump", date(2025, 6, 1), [(Machine.WARNING, 10 * DAY), (Machine.REPAIR_START, HOUR)]),
    ("cream_dispenser", date(2025, 6, 1), [(Machine.REPAIR_START, 2 * DAY), (Machine.REPAIR_END, DAY)]),
]


def _seed_machine(store, machine_type, operational_since, history=(), installed_ago=120 * DAY):
    """One machine and its status history. Skips a machine that is already there."""
    now = timezone.now()
    installed = now - installed_ago
    machine = get_or_save(
        Machine,
        {"store": store, "machine_type": machine_type, "operational_since": operational_since},
        status=Machine.NORMAL,
        status_recorded_at=installed,
        service_due_by=installed + DEFAULT_MAX_SERVICE_INTERVAL,
    )
    if machine.status_log.exists():
        return machine
    MachineStatusLog(
        machine=machine, new_status=Machine.NORMAL, source=MachineStatusLog.MACHINE, created_at=installed
    ).save()
    services.ensure_open_visit(machine)
    for status, ago in history:
        machine = services.record_status(machine, status, source=MachineStatusLog.MACHINE, recorded_at=now - ago)
    return machine


def seed_machines(ctx):
    """A working soda dispenser at every store, one machine per status at Logan Main, and one overdue machine."""
    stores = ctx["stores"]
    for store in stores.values():
        _seed_machine(store, "soda_dispenser", date(2025, 1, 15))

    logan_main = stores[seed_data.REGION_C_STORES[0][0]]
    for machine_type, operational_since, history in LOGAN_MAIN_MACHINES:
        _seed_machine(logan_main, machine_type, operational_since, history)

    # Installed 200 days ago and never serviced, so the dashboard has an overdue repair to show.
    north_logan = stores[seed_data.REGION_C_STORES[1][0]]
    _seed_machine(north_logan, "ice_machine", date(2024, 6, 1), installed_ago=200 * DAY)


SEED_STEPS = [(50, seed_machines)]
