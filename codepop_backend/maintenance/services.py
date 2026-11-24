"""Machine Maintenance Module services (LLD > Machine Maintenance Module). Owned by Dev E.

Status rules:         record_status, can_fill_orders, shutdown_deadline, ensure_open_visit
Status service:       get_machine_statuses, set_machine_status, enforce_status_shutdowns, add_machine, retire_machine
Schedule service:     get_maintenance_schedule, schedule_maintenance, cancel_maintenance, import_maintenance_csv,
                      plan_repair_route
Notification service: send_maintenance_alerts

Contract for other apps:
    store_can_fill_orders(store_id) -> bool   (used by orders._start_order)
"""

import logging
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from catalog.services import get_active_store, store_today
from common import events
from common.csv import error as csv_error
from common.csv import finish_import, read_csv, start_import, validate_rows
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.models import CsvImport
from common.outbox import CREATE, record_changes
from notifications import services as notifications
from users import roles
from users.models import Store
from users.scope import is_staff_for_store, managers_for, repair_staff_for, stores_for

from . import routing
from .models import MACHINE_STATUSES, MACHINE_TYPES, Machine, MachineStatusLog, MaintenanceSchedule

logger = logging.getLogger("codepop.maintenance")

# These statuses can never fill orders.
OFFLINE_STATUSES = {Machine.REPAIR_START, Machine.OUT_OF_ORDER}
# Changing to one of these tells the store's managers and repair staff.
ALERT_STATUSES = {Machine.WARNING, Machine.ERROR, Machine.OUT_OF_ORDER}
# LLD says one month. DurationField has no months, so 30 days.
SCHEDULE_SERVICE_WINDOW = timedelta(days=30)
# Who can see machines and visits. Only repair staff can change a machine's status.
VIEW_ROLES = {roles.REPAIR_STAFF, roles.MANAGER, roles.ADMIN, roles.SUPER_ADMIN}
# Who can schedule and cancel visits, and import maintenance records.
SCHEDULE_ROLES = {roles.REPAIR_STAFF, roles.SUPER_ADMIN}
MAX_NOTES_LENGTH = 1000
# SendMaintenanceAlerts: how far ahead a due date counts as upcoming, and how long before an alert repeats.
ALERT_WINDOW = timedelta(days=7)
ALERT_REPEAT = timedelta(hours=24)
# PlanRepairRoute: visits due this many days after the planned day are added if the day has room.
ROUTE_LOOKAHEAD = timedelta(days=7)
MAINTENANCE_CSV_HEADER = ["store_address", "machine_type", "operational_date", "status_date", "status"]
BULK_BATCH_SIZE = 1000
# A shutdown task is only queued when the deadline is this close. Redis re-delivers a task that
# waits longer than an hour, so the once-a-minute sweep queues the far-off ones when they get near.
SHUTDOWN_QUEUE_WINDOW = timedelta(seconds=60)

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


def _local_date(store, moment):
    """The calendar day of `moment` at the store. LLD dates such as scheduledDate are the store's local date."""
    return moment.astimezone(ZoneInfo(store.time_zone)).date()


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
    """Keep an open visit on or before the machine's due date (LLD status rules: a visit for every deadline).

    Creates a visit for the due date when the machine has none, and returns it. When the due date
    moved earlier than the machine's first open visit, that visit is moved up to the due date.
    """
    if machine.service_due_by is None:
        return None
    due = _local_date(machine.store, machine.service_due_by)
    first = _open_visits(machine).order_by("scheduled_date").first()
    if first is not None:
        if first.scheduled_date > due:  # not in the LLD: a visit should never sit past its machine's deadline
            first.scheduled_date = due
            first.save()
        return None
    visit = MaintenanceSchedule(
        machine=machine,
        scheduled_date=due,
        assigned_to=_least_busy_repair_staff(machine.store_id),
    )
    visit.save()
    return visit


def _queue_shutdown_check(machine_id, deadline) -> bool:
    """Queue tasks.enforce_status_shutdowns for the deadline. False (and logged) if the job queue is down."""
    from . import tasks  # tasks imports this module

    try:
        tasks.enforce_status_shutdowns.apply_async(kwargs={"machine_id": str(machine_id)}, eta=deadline)
    except Exception as exc:  # noqa: BLE001 - a queue outage must not fail a status change; the sweep catches up
        logger.warning(
            "Could not queue the shutdown check for machine %s (%s). The sweep will catch it.", machine_id, exc
        )
        return False
    return True


def _queue_shutdown_check_soon(machine, now):
    """After the transaction commits, queue the shutdown check if the machine's deadline is close."""
    deadline = shutdown_deadline(machine)
    if deadline is not None and deadline - now <= SHUTDOWN_QUEUE_WINDOW:
        machine_id = machine.id
        transaction.on_commit(lambda: _queue_shutdown_check(machine_id, deadline))


def _notify_store_staff(machine, message):
    """A machine warning Notification to each manager and repair staff member for the machine's store."""
    recipients = {user.id: user for user in [*managers_for(machine.store_id), *repair_staff_for(machine.store_id)]}
    if recipients:
        notifications.notify(
            list(recipients.values()),
            notifications.MACHINE_WARNING,
            message,
            store=machine.store,
            machine=machine,
        )


def _label(machine):
    """How a machine is named in messages, e.g. 'soda dispenser at CodePop Logan Main'."""
    return f"{machine.machine_type.replace('_', ' ')} at {machine.store.name}"


def _apply_status_rules(machine, status, now) -> bool:
    """Set the machine's fields for a status recorded at `now` (LLD status rules table). Saves nothing.

    Returns True for repair_end, when the caller also has to complete the machine's open visit.
    """
    if status != machine.status:
        machine.status_recorded_at = now
    machine.status = status

    if status in (Machine.NORMAL, Machine.REPAIR_START):
        machine.status_timer_started_at = None
    elif status == Machine.REPAIR_END:
        machine.last_serviced_at = now
        machine.is_shut_down = False
        machine.status_timer_started_at = None
        machine.service_due_by = now + machine.max_service_interval
        return True
    elif status in (Machine.WARNING, Machine.ERROR):
        if machine.status_timer_started_at is None:
            machine.status_timer_started_at = now
        if status == Machine.ERROR:
            _move_due_earlier(machine, machine.status_recorded_at + machine.max_error_duration)
    elif status == Machine.SCHEDULE_SERVICE:
        _move_due_earlier(machine, machine.status_recorded_at + SCHEDULE_SERVICE_WINDOW)
    # out_of_order changes nothing. A running timer keeps running.
    return False


def _complete_open_visit(machine, now, notes=None):
    """repair_end completes the machine's open visit (the earliest one, if it has several)."""
    visit = _open_visits(machine).order_by("scheduled_date").first()
    if visit:
        visit.completed_at = now
        if notes:
            visit.notes = notes
        visit.save()
    return visit


def record_status(machine, status, *, source, changed_by=None, csv_import_id=None, recorded_at=None, notes=None):
    """Change a machine's status, apply the status rules, and add a status log row.

    Used by SetMachineStatus and the seed. Permissions and notifications are the caller's job.
    Returns the updated machine.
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
        if _apply_status_rules(machine, status, now):
            _complete_open_visit(machine, now, notes)
        if status in (Machine.WARNING, Machine.ERROR):
            _queue_shutdown_check_soon(machine, timezone.now())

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
    if operational_since > store_today(store):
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
# Response shapes
# ---------------------------------------------------------------------------


def visit_to_dict(visit, now=None):
    """A visit as the LLD's GetMaintenanceSchedule returns it, with its machine and store."""
    now = now or timezone.now()
    machine = visit.machine
    return {
        "id": visit.id,
        "scheduledDate": visit.scheduled_date,
        "assignedToUserId": visit.assigned_to_id,
        "assignedToUsername": visit.assigned_to.username if visit.assigned_to_id else None,
        "completedAt": visit.completed_at,
        "canceledAt": visit.canceled_at,
        "notes": visit.notes,
        "machine": {
            "id": machine.id,
            "machineType": machine.machine_type,
            "status": machine.status,
            "canFillOrders": can_fill_orders(machine, now),
            "serviceDueBy": machine.service_due_by,
            "isOverdue": machine.service_due_by is not None and machine.service_due_by < now,
        },
        "store": {"id": machine.store_id, "name": machine.store.name, "address": machine.store.address},
    }


def _first_open_visit(machine):
    return _open_visits(machine).order_by("scheduled_date").first()


def machine_to_dict(machine, now=None, open_visit=False):
    """A machine as the LLD's GetMachineStatuses returns it. Pass open_visit when it is already loaded."""
    now = now or timezone.now()
    if open_visit is False:
        open_visit = _first_open_visit(machine)
    fills_orders = can_fill_orders(machine, now)
    deadline = shutdown_deadline(machine)
    counting_down = deadline is not None and fills_orders
    return {
        "id": machine.id,
        "storeId": machine.store_id,
        "storeName": machine.store.name,
        "storeAddress": machine.store.address,
        "machineType": machine.machine_type,
        "status": machine.status,
        "statusRecordedAt": machine.status_recorded_at,
        "canFillOrders": fills_orders,
        "isShutDown": machine.is_shut_down,
        "isActive": machine.is_active,
        "serviceDueBy": machine.service_due_by,
        "isOverdue": machine.service_due_by is not None and machine.service_due_by < now,
        "lastServicedAt": machine.last_serviced_at,
        "operationalSince": machine.operational_since,
        "shutdownDeadline": deadline if counting_down else None,
        "secondsUntilShutdown": int((deadline - now).total_seconds()) if counting_down else None,
        "openVisit": (
            {
                "id": open_visit.id,
                "scheduledDate": open_visit.scheduled_date,
                "assignedToUserId": open_visit.assigned_to_id,
            }
            if open_visit
            else None
        ),
    }


def _priority(machine, now):
    """Sort key: shut down or out_of_order first, then overdue, then by the machine's next deadline.

    The LLD sorts the last group by serviceDueBy. A warning does not move serviceDueBy, so the next
    deadline is the earlier of serviceDueBy and the shutdown deadline. That keeps a machine that is
    about to shut down near the top.
    """
    if machine.is_shut_down or machine.status == Machine.OUT_OF_ORDER:
        group = 0
    elif machine.service_due_by is not None and machine.service_due_by < now:
        group = 1
    else:
        group = 2
    deadlines = [machine.service_due_by, shutdown_deadline(machine) if can_fill_orders(machine, now) else None]
    deadlines = [deadline for deadline in deadlines if deadline is not None]
    return (group, not deadlines, min(deadlines, default=now))


# ---------------------------------------------------------------------------
# Status service: viewing and changing status
# ---------------------------------------------------------------------------


def _in_callers_stores(queryset, caller, store_id, field):
    """Limit a queryset to one store, or to every store the caller covers (`field` is its store id column)."""
    scope = stores_for(caller)  # None means every store
    if store_id is not None:
        in_scope = scope is None or store_id in scope
        if not in_scope or not Store.objects.filter(id=store_id).exists():
            raise NotFound("That store was not found.", code="store_not_found")
        return queryset.filter(**{field: store_id})
    if scope is not None:
        return queryset.filter(**{f"{field}__in": scope})
    return queryset


def get_machine_statuses(caller, store_id=None, statuses=None, due_within_days=None):
    """LLD GetMachineStatuses. Returns {"machines": [...]}, most urgent first."""
    if caller is None or caller.role not in VIEW_ROLES:
        raise NotPermitted("You can't view machines.", code="not_permitted")
    for status in statuses or ():
        if status not in MACHINE_STATUSES:
            raise InvalidInput("That is not a machine status.", code="status_invalid")
    if due_within_days is not None and due_within_days < 0:
        raise InvalidInput("Days can't be less than 0.", code="due_within_days_invalid")

    now = timezone.now()
    machines = _in_callers_stores(
        Machine.objects.filter(is_active=True).select_related("store"), caller, store_id, "store_id"
    )
    if statuses:
        machines = machines.filter(status__in=statuses)
    if due_within_days is not None:
        machines = machines.filter(service_due_by__lte=now + timedelta(days=due_within_days))

    machines = sorted(machines, key=lambda machine: _priority(machine, now))
    open_visits = {}
    visits = MaintenanceSchedule.objects.filter(
        machine__in=machines, completed_at__isnull=True, canceled_at__isnull=True
    ).order_by("-scheduled_date")
    for visit in visits:
        open_visits[visit.machine_id] = visit  # the earliest one wins
    return {"machines": [machine_to_dict(m, now, open_visits.get(m.id)) for m in machines]}


def set_machine_status(caller, machine_id, status, notes=None):
    """LLD SetMachineStatus. Returns the updated machine."""
    # TODO(Sprint 3): the machine itself reporting through its store system (source "machine").
    if caller is None or caller.role != roles.REPAIR_STAFF:
        raise NotPermitted("Only repair staff can change a machine's status.", code="not_permitted")
    machine = Machine.objects.filter(id=machine_id).first()
    if machine is None or not is_staff_for_store(caller, machine.store_id):
        raise NotFound("That machine was not found.", code="machine_not_found")
    if not machine.is_active:
        raise Conflict("That machine has been retired.", code="machine_retired")
    if status not in MACHINE_STATUSES:
        raise InvalidInput("That is not a machine status.", code="status_invalid")
    notes = (notes or "").strip() or None
    if notes and len(notes) > MAX_NOTES_LENGTH:
        raise InvalidInput("Notes can be at most 1,000 characters.", code="notes_too_long")
    if status == Machine.REPAIR_END and not notes:
        raise InvalidInput("Add notes on what was found or done.", code="notes_required")

    previous = machine.status
    machine = record_status(machine, status, source=MachineStatusLog.REPAIR_STAFF, changed_by=caller, notes=notes)
    if status in ALERT_STATUSES and status != previous:
        _notify_store_staff(machine, f"The {_label(machine)} is now {status.replace('_', ' ')}.")
    return machine_to_dict(machine)


def enforce_status_shutdowns(machine_id=None, store_id=None, now=None):
    """LLD EnforceStatusShutdowns. Checks one machine, one store's machines, or every machine.

    Returns the ids of the machines that were shut down. Without a machine_id (the sweep) it also
    queues a check for each machine whose deadline is less than a minute away.
    """
    now = now or timezone.now()
    running = Machine.objects.filter(is_active=True, is_shut_down=False, status_timer_started_at__isnull=False)
    if machine_id is not None:
        if not Machine.objects.filter(id=machine_id).exists():
            raise NotFound("That machine was not found.", code="machine_not_found")
        running = running.filter(id=machine_id)
    elif store_id is not None:
        running = running.filter(store_id=store_id)

    shut_down = []
    for candidate_id in list(running.values_list("id", flat=True)):
        with transaction.atomic():
            machine = Machine.objects.select_for_update().get(id=candidate_id)
            deadline = shutdown_deadline(machine)
            # The timer may have been cleared, or the machine repaired, since the list was read.
            if deadline is None or machine.is_shut_down or not machine.is_active or machine.status in OFFLINE_STATUSES:
                continue
            if now < deadline:
                if machine_id is None and deadline - now <= SHUTDOWN_QUEUE_WINDOW:
                    _queue_shutdown_check(machine.id, deadline)
                continue
            machine.is_shut_down = True
            machine.save()
            MachineStatusLog(
                machine=machine,
                previous_status=machine.status,
                new_status=machine.status,
                source=MachineStatusLog.AUTO_SHUTDOWN,
                created_at=now,
            ).save()
        _notify_store_staff(machine, f"The {_label(machine)} has been shut down and needs service.")
        shut_down.append(machine.id)
    return shut_down


# ---------------------------------------------------------------------------
# Schedule service
# ---------------------------------------------------------------------------


def get_maintenance_schedule(
    caller, store_id=None, assigned_to_user_id=None, start_date=None, end_date=None, include_completed=False
):
    """LLD GetMaintenanceSchedule. Returns {"visits": [...]}, most urgent first."""
    if caller is None or caller.role not in VIEW_ROLES:
        raise NotPermitted("You can't view the maintenance schedule.", code="not_permitted")
    if start_date and end_date and start_date > end_date:
        raise InvalidInput("The start date has to be before the end date.", code="date_range_invalid")

    now = timezone.now()
    visits = _in_callers_stores(
        MaintenanceSchedule.objects.select_related("machine__store", "assigned_to"),
        caller,
        store_id,
        "machine__store_id",
    )
    if assigned_to_user_id is not None:
        if not get_user_model().objects.filter(id=assigned_to_user_id, role=roles.REPAIR_STAFF).exists():
            raise NotFound("That repair staff member was not found.", code="user_not_found")
        visits = visits.filter(assigned_to_id=assigned_to_user_id)
    is_open = Q(completed_at__isnull=True, canceled_at__isnull=True)
    if not include_completed:
        visits = visits.filter(is_open, machine__is_active=True)
    if start_date or end_date:
        in_range = Q()
        if start_date:
            in_range &= Q(scheduled_date__gte=start_date)
        if end_date:
            in_range &= Q(scheduled_date__lte=end_date)
        # Overdue visits are always included.
        visits = visits.filter(in_range | (is_open & Q(machine__service_due_by__lt=now)))

    visits = sorted(visits, key=lambda visit: (_priority(visit.machine, now), visit.scheduled_date))
    return {"visits": [visit_to_dict(visit, now) for visit in visits]}


def schedule_maintenance(caller, machine_id, scheduled_date, assigned_to_user_id=None, visit_id=None, notes=None):
    """LLD ScheduleMaintenance: a new visit, or an open visit moved or reassigned. Returns the visit."""
    if caller is None or caller.role not in SCHEDULE_ROLES:
        raise NotPermitted("Only repair staff can schedule maintenance.", code="not_permitted")
    notes = (notes or "").strip() or None
    if notes and len(notes) > MAX_NOTES_LENGTH:
        raise InvalidInput("Notes can be at most 1,000 characters.", code="notes_too_long")

    with transaction.atomic():
        machine = Machine.objects.select_related("store").filter(id=machine_id).first()
        if machine is None or not is_staff_for_store(caller, machine.store_id):
            raise NotFound("That machine was not found.", code="machine_not_found")
        if not machine.is_active:
            raise Conflict("That machine has been retired.", code="machine_retired")

        visit = None
        if visit_id is not None:
            visit = MaintenanceSchedule.objects.select_for_update().filter(id=visit_id, machine=machine).first()
            if visit is None:
                raise NotFound("That visit was not found.", code="visit_not_found")
            if visit.completed_at or visit.canceled_at:
                raise Conflict("That visit is already completed or canceled.", code="visit_closed")

        today = store_today(machine.store)
        if scheduled_date < today:
            raise InvalidInput("The visit can't be in the past.", code="date_in_past")
        if machine.service_due_by is not None:
            due = _local_date(machine.store, machine.service_due_by)
            # Not in the LLD: once a machine is overdue every date is past its deadline, so any day from today is allowed.
            if due >= today and scheduled_date > due:
                raise InvalidInput(f"The visit has to be on or before {due:%b %d, %Y}.", code="date_after_due")

        if assigned_to_user_id is not None:
            assignee = repair_staff_for(machine.store_id).filter(id=assigned_to_user_id).first()
            if assignee is None:
                raise InvalidInput("That person isn't repair staff for this store.", code="assignee_invalid")
        elif caller.role == roles.REPAIR_STAFF:
            assignee = caller
        else:  # a super_admin isn't repair staff: keep who has it, or pick the least busy person
            assignee = visit.assigned_to if visit else _least_busy_repair_staff(machine.store_id)

        if visit is None:
            visit = MaintenanceSchedule(machine=machine)
        visit.machine = machine
        visit.scheduled_date = scheduled_date
        visit.assigned_to = assignee
        if notes is not None:
            visit.notes = notes
        visit.save()

    if assignee is not None and assignee.id != caller.id:
        notifications.notify(
            [assignee],
            notifications.OTHER,
            f"You have a service visit for the {_label(machine)} on {scheduled_date:%b %d, %Y}.",
            store=machine.store,
            machine=machine,
        )
    return visit_to_dict(visit)


def cancel_maintenance(caller, visit_id, reason):
    """LLD CancelMaintenance. Returns the canceled visit."""
    if caller is None or caller.role not in SCHEDULE_ROLES:
        raise NotPermitted("Only repair staff can cancel maintenance.", code="not_permitted")
    reason = (reason or "").strip()
    if not 10 <= len(reason) <= 500:
        raise InvalidInput("Give a reason between 10 and 500 characters.", code="reason_invalid")

    now = timezone.now()
    with transaction.atomic():
        visit = (
            MaintenanceSchedule.objects.select_for_update(of=("self",))
            .select_related("machine__store", "assigned_to")
            .filter(id=visit_id)
            .first()
        )
        if visit is None or not is_staff_for_store(caller, visit.machine.store_id):
            raise NotFound("That visit was not found.", code="visit_not_found")
        if visit.completed_at or visit.canceled_at:
            raise Conflict("That visit is already completed or canceled.", code="visit_closed")
        machine = visit.machine
        if machine.service_due_by is not None and _open_visits(machine).count() == 1:
            raise Conflict(
                "This is the machine's only visit before its deadline. Move it instead of canceling it.",
                code="only_open_visit",
            )
        visit.canceled_at = now
        visit.notes = f"{visit.notes}\n{reason}" if visit.notes else reason
        visit.save()

    if visit.assigned_to_id and visit.assigned_to_id != caller.id:
        notifications.notify(
            [visit.assigned_to],
            notifications.OTHER,
            f"Your service visit for the {_label(machine)} on {visit.scheduled_date:%b %d, %Y} was canceled.",
            store=machine.store,
            machine=machine,
        )
    return visit_to_dict(visit, now)


# --- ImportMaintenanceCSV ------------------------------------------------------------------------


def _row_context(caller) -> dict:
    """Lookups for MaintenanceRowSerializer, built once per file so checking a row never queries the database."""
    stores = Store.objects.filter(is_active=True)
    scope = stores_for(caller)
    if scope is not None:
        stores = stores.filter(id__in=scope)
    by_address, zones, today = {}, {}, {}
    for store in stores:
        by_address.setdefault(" ".join(store.address.split()).lower(), []).append(store)
        zones[store.id] = ZoneInfo(store.time_zone)
        today[store.id] = store_today(store)
    return {"stores": by_address, "zones": zones, "today": today, "now": timezone.now()}


def _machine_key(row):
    """ImportMaintenanceCSV finds a machine by (store, machine_type, operational_date)."""
    return (row["store_address"].id, row["machine_type"], row["operational_date"])


def _existing_machines(keys) -> dict:
    """{machine key: Machine} for the keys that already have a machine. An active machine wins over a retired one."""
    found = {}
    machines = Machine.objects.filter(store_id__in={key[0] for key in keys}).select_related("store")
    for machine in machines.order_by("is_active"):  # active ones last, so they replace retired ones
        key = (machine.store_id, machine.machine_type, machine.operational_since)
        if key in keys:
            found[key] = machine
    return found


def _cross_row_errors(by_machine, existing) -> list:
    """Checks that need more than one row: a retired machine, and repair_end without repair_start before it."""
    errors = []
    for key, rows in by_machine.items():
        machine = existing.get(key)
        if machine is not None and not machine.is_active:
            errors += [csv_error(line, "machine_type", "This machine has been retired.") for line, _ in rows]
            continue
        previous = machine.status if machine is not None else None
        for line, row in rows:
            if row["status"] == Machine.REPAIR_END and previous != Machine.REPAIR_START:
                errors.append(csv_error(line, "status", "repair-end needs a repair-start before it."))
            previous = row["status"]
    return errors


def _write_maintenance_rows(csv_import, by_machine, existing) -> dict:
    """LLD step 4: one status log row per new CSV row, and each machine's status from its newest rows."""
    now = timezone.now()
    logged = set(
        MachineStatusLog.objects.filter(machine__in=list(existing.values())).values_list(
            "machine_id", "new_status", "created_at"
        )
    )
    logs, counts = [], {"written": 0, "skipped": 0, "created": 0, "updated": 0}
    for key, rows in by_machine.items():
        machine = existing.get(key)
        is_new = machine is None
        if is_new:
            store, machine_type, operational_since = rows[0][1]["store_address"], key[1], key[2]
            installed = datetime.combine(operational_since, time.min, tzinfo=ZoneInfo(store.time_zone)).astimezone(UTC)
            machine = Machine(
                store=store,
                machine_type=machine_type,
                operational_since=operational_since,
                status=Machine.NORMAL,
                status_recorded_at=installed,
            )
            machine.service_due_by = installed + machine.max_service_interval
        due_before = None if is_new else machine.service_due_by

        new_logs, status_changed, repair_ended_at, previous = [], False, None, None
        for _, row in rows:
            status, when = row["status"], row["status_date"]
            if (machine.id, status, when) in logged:
                counts["skipped"] += 1  # already imported: the same file can be uploaded twice
                continue
            logged.add((machine.id, status, when))
            if is_new or when > machine.status_recorded_at:  # older rows only add history
                if new_logs or not is_new:
                    previous = machine.status
                if _apply_status_rules(machine, status, when):
                    repair_ended_at = when
                status_changed = True
            new_logs.append(
                MachineStatusLog(
                    machine=machine,
                    previous_status=previous,
                    new_status=status,
                    source=MachineStatusLog.CSV_IMPORT,
                    csv_import_id=csv_import.id,
                    created_at=when,
                )
            )
            previous = status
        if not new_logs:
            continue

        if is_new or status_changed:
            machine.save()
        if repair_ended_at is not None and not is_new:
            _complete_open_visit(machine, repair_ended_at)
        if machine.service_due_by != due_before:
            ensure_open_visit(machine)
        if status_changed:
            _queue_shutdown_check_soon(machine, now)
        logs += new_logs
        counts["written"] += len(new_logs)
        counts["created" if is_new else "updated"] += 1

    # bulk_create skips save(), so set the sync fields here.
    for log in logs:
        log.stamp_sync_fields()
    MachineStatusLog.objects.bulk_create(logs, batch_size=BULK_BATCH_SIZE)
    record_changes(logs, CREATE)  # bulk_create skips save()
    # TODO(Sprint 3): rows for other stores go to each store's node instead of being written here.
    return counts


def import_to_dict(csv_import, *, rows_read, counts=None) -> dict:
    counts = counts or {}
    return {
        "id": csv_import.id,
        "status": csv_import.status,
        "fileName": csv_import.file_name,
        "createdAt": csv_import.created_at,
        "rowsRead": rows_read,
        "rowsWritten": counts.get("written", 0),
        "rowsSkipped": counts.get("skipped", 0),
        "machinesCreated": counts.get("created", 0),
        "machinesUpdated": counts.get("updated", 0),
        "errors": csv_import.errors or [],
    }


def import_maintenance_csv(caller, upload) -> dict:
    """LLD ImportMaintenanceCSV.

    File problems (no file, not CSV, too big, wrong header) raise InvalidInput and save nothing.
    Row problems fail the import and are returned in its `errors` as {line, field, message};
    nothing else is saved. Otherwise every new row is saved and the import succeeds.
    """
    from .serializers import MaintenanceRowSerializer  # serializers imports the models, not this module

    if caller is None or caller.role not in SCHEDULE_ROLES:
        raise NotPermitted("Only repair staff can import maintenance records.", code="not_permitted")
    with transaction.atomic():
        csv_import = start_import(caller, CsvImport.MAINTENANCE, getattr(upload, "name", None))
        rows, errors = read_csv(upload, MAINTENANCE_CSV_HEADER)  # raises (and rolls back) for file problems
        rows_read = len(rows) + len(errors)
        valid, row_errors = validate_rows(rows, MaintenanceRowSerializer, context=_row_context(caller))
        errors += row_errors

        by_machine = {}
        for line, row in valid:
            by_machine.setdefault(_machine_key(row), []).append((line, row))
        for machine_rows in by_machine.values():
            machine_rows.sort(key=lambda item: item[1]["status_date"])
        existing = _existing_machines(set(by_machine))
        errors += _cross_row_errors(by_machine, existing)
        if errors:
            return import_to_dict(finish_import(csv_import, errors), rows_read=rows_read)

        counts = _write_maintenance_rows(csv_import, by_machine, existing)
        finish_import(csv_import, [])
    return import_to_dict(csv_import, rows_read=rows_read, counts=counts)


# --- PlanRepairRoute -----------------------------------------------------------------------------


class _Stop:
    """One store on a repair route, with the caller's visits there."""

    def __init__(self, store):
        self.store = store
        self.point = (float(store.latitude), float(store.longitude))
        self.visits = []

    @property
    def machines(self):
        return list({visit.machine_id: visit.machine for visit in self.visits}.values())

    @property
    def minutes_on_site(self):
        return routing.MINUTES_PER_MACHINE * len(self.machines)

    def is_required(self, date, now) -> bool:
        """A stop has to be made if any machine there is shut down, out of order, overdue, or due by `date`."""
        for machine in self.machines:
            due = machine.service_due_by
            if machine.is_shut_down or machine.status == Machine.OUT_OF_ORDER:
                return True
            if due is not None and (due < now or _local_date(self.store, due) <= date):
                return True
        return False

    def priority(self, now):
        return min(_priority(machine, now) for machine in self.machines)


def _visits_to_plan(caller, date, visit_ids, now) -> list:
    """The caller's open visits for the route: the ones asked for, or everything due around `date`."""
    visits = MaintenanceSchedule.objects.select_related("machine__store", "assigned_to")
    if visit_ids:
        found = {visit.id: visit for visit in visits.filter(id__in=visit_ids, assigned_to=caller)}
        for visit_id in visit_ids:
            visit = found.get(visit_id)
            if visit is None:
                raise NotFound("One of those visits was not found.", code="visit_not_found")
            if visit.completed_at or visit.canceled_at:
                raise Conflict("One of those visits is already completed or canceled.", code="visit_closed")
        return [found[visit_id] for visit_id in dict.fromkeys(visit_ids)]
    # Not in the LLD: a machine that can't run is a required stop, so its visit is planned however far off it is.
    down = Q(machine__is_shut_down=True) | Q(machine__status=Machine.OUT_OF_ORDER)
    return list(
        visits.filter(
            Q(scheduled_date__lte=date + ROUTE_LOOKAHEAD) | Q(machine__service_due_by__lt=now) | down,
            assigned_to=caller,
            completed_at__isnull=True,
            canceled_at__isnull=True,
            machine__is_active=True,
        )
    )


def plan_repair_route(caller, date, start_latitude=None, start_longitude=None, visit_ids=None, save=False):
    """LLD PlanRepairRoute: the caller's stops for one workday, in the order that cuts driving time.

    Required stops are always kept. Optional stops are added, most urgent first, while the day stays
    within 8 hours. With `save`, the visits on the route are moved to `date`.
    """
    if caller is None or caller.role != roles.REPAIR_STAFF:
        raise NotPermitted("Only repair staff can plan a repair route.", code="not_permitted")
    start = None
    if (start_latitude is None) != (start_longitude is None):
        raise InvalidInput("Send both latitude and longitude, or neither.", code="start_invalid")
    if start_latitude is not None:
        if not (-90 <= start_latitude <= 90 and -180 <= start_longitude <= 180):
            raise InvalidInput("That starting location is not valid.", code="start_invalid")
        start = (start_latitude, start_longitude)

    now = timezone.now()
    visits = _visits_to_plan(caller, date, visit_ids, now)
    if not visits:
        raise InvalidInput("You have no visits to plan for that day.", code="no_visits")

    stops = {}
    for visit in visits:
        store = visit.machine.store
        stops.setdefault(store.id, _Stop(store)).visits.append(visit)
    if date < min(store_today(stop.store) for stop in stops.values()):
        raise InvalidInput("The day to plan can't be in the past.", code="date_in_past")

    by_urgency = sorted(stops.values(), key=lambda stop: stop.priority(now))
    required = [stop for stop in by_urgency if stop.is_required(date, now)]
    optional = [stop for stop in by_urgency if stop not in required]

    route = routing.two_opt(start, routing.nearest_neighbor(start, required))
    left_out = []
    for stop in optional:
        longer = routing.cheapest_insertion(start, route, stop)
        if routing.working_minutes(start, longer) <= routing.WORKDAY_MINUTES:
            route = longer
        else:
            left_out.append(stop)

    if save:
        with transaction.atomic():
            for stop in route:
                today = store_today(stop.store)
                for visit in stop.visits:
                    due = visit.machine.service_due_by
                    due = _local_date(stop.store, due) if due is not None else None
                    past_deadline = due is not None and due >= today and date > due
                    if visit.scheduled_date != date and not past_deadline:  # never moved past its deadline
                        visit.scheduled_date = date
                        visit.save()

    result_stops, clock, here = [], 0.0, start
    for stop in route:
        drive = routing.travel_minutes(here, stop.point) if here else 0.0
        clock += drive
        result_stops.append(
            {
                "store": {
                    "id": stop.store.id,
                    "name": stop.store.name,
                    "address": stop.store.address,
                    "latitude": stop.store.latitude,
                    "longitude": stop.store.longitude,
                },
                "isRequired": stop in required,
                "travelMinutes": round(drive),
                "arrivalAfterMinutes": round(clock),
                "minutesOnSite": stop.minutes_on_site,
                "visits": [visit_to_dict(visit, now) for visit in stop.visits],
            }
        )
        clock += stop.minutes_on_site
        here = stop.point

    travel = routing.route_travel_minutes(start, route)
    working = routing.working_minutes(start, route)
    return {
        "date": date,
        "stops": result_stops,
        "totalTravelMinutes": round(travel),
        "totalWorkingMinutes": round(working),
        "visitsLeftOut": [visit_to_dict(visit, now) for stop in left_out for visit in stop.visits],
        "warning": (
            "The stops that have to be made today take more than 8 hours."
            if working > routing.WORKDAY_MINUTES
            else None
        ),
        "saved": bool(save),
    }


# ---------------------------------------------------------------------------
# Notification service
# ---------------------------------------------------------------------------


def _time_left(delta) -> str:
    """'3 days', '5 hours' or '20 minutes', for alert messages."""
    minutes = max(int(delta.total_seconds() // 60), 0)
    for size, name in ((1440, "day"), (60, "hour"), (1, "minute")):
        if minutes >= size or size == 1:
            count = minutes // size
            return f"{count} {name}{'' if count == 1 else 's'}"
    return "0 minutes"


def _alerts_for(machine, now) -> list:
    """The alerts a machine needs right now, as (alert kind, message)."""
    alerts = []
    deadline = shutdown_deadline(machine)
    if deadline is not None and can_fill_orders(machine, now):
        on_error_clock = (
            machine.status == Machine.ERROR
            and machine.status_recorded_at + machine.max_error_duration
            <= machine.status_timer_started_at + machine.max_warning_duration
        )
        limit = machine.max_error_duration if on_error_clock else machine.max_warning_duration
        if deadline - now < limit / 4:
            alerts.append(
                (notifications.WARNING_EXPIRING, f"The {_label(machine)} shuts down in {_time_left(deadline - now)}.")
            )
    due = machine.service_due_by
    if due is not None and due < now:
        alerts.append((notifications.SERVICE_OVERDUE, f"Service for the {_label(machine)} is overdue."))
    elif due is not None and due <= now + ALERT_WINDOW:
        day = _local_date(machine.store, due)
        alerts.append((notifications.SERVICE_UPCOMING, f"The {_label(machine)} needs service by {day:%b %d, %Y}."))
    return alerts


def send_maintenance_alerts(store_id=None, now=None) -> dict:
    """LLD SendMaintenanceAlerts, for one store's machines (or every machine). Returns Notifications sent, by kind."""
    now = now or timezone.now()
    machines = Machine.objects.filter(is_active=True).select_related("store")
    machines = machines.filter(Q(status_timer_started_at__isnull=False) | Q(service_due_by__lte=now + ALERT_WINDOW))
    if store_id is not None:
        machines = machines.filter(store_id=store_id)

    sent = dict.fromkeys(notifications.ALERT_KINDS, 0)
    for machine in machines:
        alerts = _alerts_for(machine, now)
        if not alerts:
            continue
        visit = _open_visits(machine).filter(assigned_to__isnull=False).select_related("assigned_to").first()
        repair_staff = [visit.assigned_to] if visit else list(repair_staff_for(machine.store_id))
        if not repair_staff:
            logger.warning("%s has no repair staff to alert about its machines.", machine.store.name)
        for kind, message in alerts:
            recipients = {user.id: user for user in repair_staff}
            if kind == notifications.SERVICE_OVERDUE:
                recipients.update({user.id: user for user in managers_for(machine.store_id)})
            to_tell = [
                user
                for user in recipients.values()
                if not notifications.recently_notified(
                    user,
                    notifications.MACHINE_WARNING,
                    machine=machine,
                    alert_kind=kind,
                    since=now - ALERT_REPEAT,
                    unread_only=True,
                )
            ]
            if to_tell:
                notifications.notify(
                    to_tell,
                    notifications.MACHINE_WARNING,
                    message,
                    store=machine.store,
                    machine=machine,
                    alert_kind=kind,
                )
                sent[kind] += len(to_tell)
    return sent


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
