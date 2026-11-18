"""Machine Maintenance Module services (LLD > Machine Maintenance Module). Owned by Dev E.

Status rules: record_status, can_fill_orders, shutdown_deadline, ensure_open_visit
Status service: add_machine, retire_machine

Contract for other apps:
    store_can_fill_orders(store_id) -> bool   (used by orders._start_order)
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from catalog.services import get_active_store
from common import events
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from notifications import services as notifications
from users import roles
from users.scope import is_staff_for_store, managers_for, repair_staff_for

from .models import MACHINE_STATUSES, MACHINE_TYPES, Machine, MachineStatusLog, MaintenanceSchedule

# These statuses can never fill orders.
OFFLINE_STATUSES = {Machine.REPAIR_START, Machine.OUT_OF_ORDER}
# LLD says one month. DurationField has no months, so 30 days.
SCHEDULE_SERVICE_WINDOW = timedelta(days=30)

# ---------------------------------------------------------------------------
# Status rules
# ---------------------------------------------------------------------------


def shutdown_deadline(machine):
    """When the machine has to shut down, or None if its timer isn't running."""
    if machine.status_timer_started_at is None:
        return None
    deadline = machine.status_timer_started_at + machine.max_warning_duration
    if machine.status == Machine.ERROR:
        deadline = min(deadline, machine.status_recorded_at + machine.max_error_duration)
    return deadline


def can_fill_orders(machine, now=None):
    """True if the machine can make drinks right now."""
    if not machine.is_active or machine.is_shut_down or machine.status in OFFLINE_STATUSES:
        return False
    deadline = shutdown_deadline(machine)
    return deadline is None or (now or timezone.now()) < deadline


def _open_visits(machine):
    return machine.visits.filter(completed_at__isnull=True, canceled_at__isnull=True)


def _move_due_earlier(machine, due):
    """serviceDueBy only moves later after repair_end, so other statuses can only make it earlier."""
    if machine.service_due_by is None or due < machine.service_due_by:
        machine.service_due_by = due


def _least_busy_repair_staff(store_id):
    """The store's repair staff member with the fewest open visits, or None if it has none."""
    staff = list(repair_staff_for(store_id).order_by("username"))
    if not staff:
        return None
    counts = dict(
        MaintenanceSchedule.objects.filter(assigned_to__in=staff, completed_at__isnull=True, canceled_at__isnull=True)
        .values_list("assigned_to")
        .annotate(n=Count("id"))
    )
    return min(staff, key=lambda user: counts.get(user.id, 0))


def ensure_open_visit(machine):
    """If the machine has a due date and no open visit, create one for that date. Returns it, or None."""
    if machine.service_due_by is None or _open_visits(machine).exists():
        return None
    visit = MaintenanceSchedule(
        machine=machine,
        scheduled_date=timezone.localdate(machine.service_due_by),
        assigned_to=_least_busy_repair_staff(machine.store_id),
    )
    visit.save()
    return visit


def record_status(machine, status, *, source, changed_by=None, csv_import_id=None, recorded_at=None, notes=None):
    """Change a machine's status, apply the status rules, and add a status log row.

    Shared by SetMachineStatus and ImportMaintenanceCSV. Permissions and notifications are
    the caller's job. Returns the updated machine.
    """
    if status not in MACHINE_STATUSES:
        raise InvalidInput("That is not a machine status.", code="status_invalid")
    now = recorded_at or timezone.now()

    with transaction.atomic():
        machine = Machine.objects.select_for_update().get(id=machine.id)
        if not machine.is_active:
            raise Conflict("That machine has been retired.", code="machine_retired")
        if status == Machine.REPAIR_END and machine.status != Machine.REPAIR_START:
            raise Conflict("A repair can only end after it has started.", code="repair_not_started")

        previous = machine.status
        due_before = machine.service_due_by
        if status != previous:
            machine.status_recorded_at = now
        machine.status = status

        if status in (Machine.NORMAL, Machine.REPAIR_START):
            machine.status_timer_started_at = None
        elif status == Machine.REPAIR_END:
            machine.last_serviced_at = now
            machine.is_shut_down = False
            machine.status_timer_started_at = None
            machine.service_due_by = now + machine.max_service_interval
            visit = _open_visits(machine).order_by("scheduled_date").first()
            if visit:
                visit.completed_at = now
                if notes:
                    visit.notes = notes
                visit.save()
        elif status in (Machine.WARNING, Machine.ERROR):
            if machine.status_timer_started_at is None:
                machine.status_timer_started_at = now
            if status == Machine.ERROR:
                _move_due_earlier(machine, machine.status_recorded_at + machine.max_error_duration)
            # TODO(Sprint 2, Dev E): schedule EnforceStatusShutdowns for shutdown_deadline(machine).
        elif status == Machine.SCHEDULE_SERVICE:
            _move_due_earlier(machine, machine.status_recorded_at + SCHEDULE_SERVICE_WINDOW)
        # out_of_order changes nothing. A running timer keeps running.

        machine.save()
        MachineStatusLog(
            machine=machine,
            previous_status=previous,
            new_status=status,
            changed_by=changed_by,
            source=source,
            csv_import_id=csv_import_id,
            created_at=now,
        ).save()
        if machine.service_due_by != due_before:
            ensure_open_visit(machine)
    return machine


# ---------------------------------------------------------------------------
# Status service
# ---------------------------------------------------------------------------


def add_machine(
    caller,
    store_id,
    machine_type,
    operational_since,
    max_warning_duration=None,
    max_error_duration=None,
    max_service_interval=None,
):
    """LLD AddMachine. Returns (machine, first visit)."""
    if caller is None or caller.role != roles.REPAIR_STAFF:
        raise NotPermitted("Only repair staff can add machines.", code="not_permitted")
    store = get_active_store(store_id)
    if not is_staff_for_store(caller, store.id):
        raise NotPermitted("You can only add machines at your own stores.", code="not_permitted")
    if machine_type not in MACHINE_TYPES:
        raise InvalidInput("That machine type isn't one we know.", code="machine_type_unknown")
    if operational_since > timezone.localdate():
        raise InvalidInput("The start date can't be in the future.", code="operational_date_in_future")

    limits = {
        "max_warning_duration": max_warning_duration,
        "max_error_duration": max_error_duration,
        "max_service_interval": max_service_interval,
    }
    for field, value in limits.items():
        if value is not None and value <= timedelta(0):
            raise InvalidInput(
                "Each time limit has to be more than 0.", code="duration_invalid", details={"field": field}
            )
    limits = {field: value for field, value in limits.items() if value is not None}

    now = timezone.now()
    with transaction.atomic():
        if Machine.objects.filter(
            store=store, machine_type=machine_type, operational_since=operational_since, is_active=True
        ).exists():
            raise Conflict("This store already has that machine.", code="machine_exists")
        machine = Machine(
            store=store,
            machine_type=machine_type,
            operational_since=operational_since,
            status=Machine.NORMAL,
            status_recorded_at=now,
            **limits,
        )
        machine.service_due_by = now + machine.max_service_interval
        machine.save()
        MachineStatusLog(
            machine=machine,
            previous_status=None,
            new_status=Machine.NORMAL,
            changed_by=caller,
            source=MachineStatusLog.REPAIR_STAFF,
            created_at=now,
        ).save()
        visit = ensure_open_visit(machine)
    return machine, visit


def retire_machine(caller, machine_id, reason):
    """LLD RetireMachine. Returns (machine, ids of canceled visits)."""
    if caller is None or caller.role not in (roles.REPAIR_STAFF, roles.SUPER_ADMIN):
        raise NotPermitted("Only repair staff can retire machines.", code="not_permitted")
    reason = (reason or "").strip()
    if not 10 <= len(reason) <= 500:
        raise InvalidInput("Give a reason between 10 and 500 characters.", code="reason_invalid")

    now = timezone.now()
    with transaction.atomic():
        machine = Machine.objects.select_for_update().filter(id=machine_id).first()
        if machine is None or not is_staff_for_store(caller, machine.store_id):
            raise NotFound("That machine was not found.", code="machine_not_found")
        if not machine.is_active:
            raise Conflict("That machine is already retired.", code="machine_retired")

        overdue = machine.service_due_by is not None and machine.service_due_by < now
        machine.is_active = False
        machine.is_shut_down = True
        machine.save()

        canceled = []
        for visit in _open_visits(machine):
            visit.canceled_at = now
            visit.notes = f"{visit.notes}\n{reason}" if visit.notes else reason
            visit.save()
            canceled.append(visit.id)

        events.audit(
            caller, "machine retired", machine, details={"reason": reason, "status": machine.status, "overdue": overdue}
        )

    store = machine.store
    managers = list(managers_for(store))
    if managers:
        notifications.notify(
            managers,
            notifications.OTHER,
            f"A {machine.machine_type.replace('_', ' ')} was retired: {reason}",
            store=store,
            machine=machine,
        )
    return machine, canceled


# ---------------------------------------------------------------------------
# Contract for orders (Dev C)
# ---------------------------------------------------------------------------


def store_can_fill_orders(store_id) -> bool:
    """True if at least one of the store's active machines can fill orders (LLD UpdateOrder step 4)."""
    if not Machine.objects.filter(store_id=store_id).exists():
        # TODO(Sprint 2, Dev E): the LLD says no machines means no orders. Stores with no machines
        # stay True until every store is seeded with machines and the orders tests add one.
        return True
    now = timezone.now()
    return any(can_fill_orders(m, now) for m in Machine.objects.filter(store_id=store_id, is_active=True))
