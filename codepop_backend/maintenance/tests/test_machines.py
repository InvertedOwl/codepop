"""Tests for GetMachineStatuses, SetMachineStatus and EnforceStatusShutdowns."""

from datetime import timedelta
from unittest import mock
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user
from maintenance import services, tasks
from maintenance.models import Machine, MachineStatusLog
from maintenance.tests.factories import make_machine, make_staff, make_visit
from users import roles

DAY = timedelta(days=1)


def warning_machine(store, days_in_warning, **extra):
    """A machine that has been in warning for this many days (the default limit is 90)."""
    started = timezone.now() - days_in_warning * DAY
    extra.setdefault("status", Machine.WARNING)
    return make_machine(store, status_recorded_at=started, status_timer_started_at=started, **extra)


class GetMachineStatusesTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)
        self.now = timezone.now()

    def ids(self, caller=None, **kwargs):
        return [m["id"] for m in services.get_machine_statuses(caller or self.repair, **kwargs)["machines"]]

    def test_most_urgent_machines_come_first(self):
        later = make_machine(self.store, service_due_by=self.now + 100 * DAY)
        sooner = make_machine(self.store, service_due_by=self.now + 50 * DAY)
        overdue = make_machine(self.store, service_due_by=self.now - DAY)
        broken = make_machine(self.store, status=Machine.OUT_OF_ORDER, service_due_by=self.now + 80 * DAY)
        self.assertEqual(self.ids(), [broken.id, overdue.id, sooner.id, later.id])

    def test_a_machine_about_to_shut_down_comes_before_later_service_dates(self):
        routine = make_machine(self.store, service_due_by=self.now + 20 * DAY)
        expiring = warning_machine(self.store, 85, service_due_by=self.now + 100 * DAY)  # shuts down in 5 days
        self.assertEqual(self.ids(), [expiring.id, routine.id])

    def test_machine_details(self):
        machine = warning_machine(self.store, 80, service_due_by=self.now - DAY)
        visit = make_visit(machine, assigned_to=self.repair)
        result = services.get_machine_statuses(self.repair)["machines"][0]

        self.assertEqual(result["storeName"], self.store.name)
        self.assertEqual(result["status"], Machine.WARNING)
        self.assertTrue(result["canFillOrders"])
        self.assertTrue(result["isOverdue"])
        self.assertAlmostEqual(result["secondsUntilShutdown"], 10 * 86400, delta=60)
        self.assertEqual(result["openVisit"]["id"], visit.id)
        self.assertEqual(result["openVisit"]["assignedToUserId"], self.repair.id)

    def test_no_shutdown_countdown_without_a_timer(self):
        make_machine(self.store)
        result = services.get_machine_statuses(self.repair)["machines"][0]
        self.assertIsNone(result["secondsUntilShutdown"])
        self.assertIsNone(result["openVisit"])

    def test_filters(self):
        normal = make_machine(self.store, service_due_by=self.now + 100 * DAY)
        error = make_machine(self.store, status=Machine.ERROR, service_due_by=self.now + 3 * DAY)
        overdue = make_machine(self.store, service_due_by=self.now - DAY)
        self.assertEqual(self.ids(statuses=[Machine.ERROR]), [error.id])
        self.assertEqual(self.ids(due_within_days=7), [overdue.id, error.id])
        self.assertEqual(len(self.ids(store_id=self.store.id)), 3)
        self.assertIn(normal.id, self.ids())

    def test_retired_machines_are_left_out(self):
        make_machine(self.store, is_active=False, is_shut_down=True)
        self.assertEqual(self.ids(), [])

    def test_staff_only_see_their_own_stores(self):
        other_store = make_store("Other")
        mine = make_machine(self.store)
        theirs = make_machine(other_store)
        manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        boss_of_all = make_user(self.store, username="super", role=roles.SUPER_ADMIN)

        self.assertEqual(self.ids(caller=manager), [mine.id])
        self.assertCountEqual(self.ids(caller=boss_of_all), [mine.id, theirs.id])
        with self.assertRaises(NotFound):
            self.ids(caller=manager, store_id=other_store.id)

    def test_customers_and_guests_cannot_view(self):
        customer = make_user(self.store, username="casey")
        for caller in (customer, None):
            with self.assertRaises(NotPermitted):
                services.get_machine_statuses(caller)

    def test_store_not_found(self):
        boss_of_all = make_user(self.store, username="super", role=roles.SUPER_ADMIN)
        with self.assertRaises(NotFound):
            self.ids(caller=boss_of_all, store_id=uuid4())

    def test_invalid_status(self):
        with self.assertRaises(InvalidInput):
            self.ids(statuses=["broken"])


class SetMachineStatusTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)
        self.manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        self.machine = make_machine(self.store)

    def set(self, status, caller=None, **kwargs):
        return services.set_machine_status(caller or self.repair, self.machine.id, status, **kwargs)

    def assertRefused(self, exc, code, status, **kwargs):  # noqa: N802
        with self.assertRaises(exc) as ctx:
            self.set(status, **kwargs)
        self.assertEqual(ctx.exception.code, code)

    def test_repair_staff_change_the_status(self):
        result = self.set(Machine.WARNING)
        self.assertEqual(result["status"], Machine.WARNING)
        self.assertIsNotNone(result["secondsUntilShutdown"])
        log = self.machine.status_log.get()
        self.assertEqual((log.previous_status, log.new_status), (Machine.NORMAL, Machine.WARNING))
        self.assertEqual((log.source, log.changed_by), (MachineStatusLog.REPAIR_STAFF, self.repair))

    def test_warning_tells_managers_and_repair_staff_once(self):
        with mock.patch.object(services.notifications, "notify") as notify:
            self.set(Machine.WARNING)
            self.set(Machine.WARNING)  # the same status again sends nothing new
            self.set(Machine.NORMAL)  # normal is not an alert
        notify.assert_called_once()
        recipients, kind, _message = notify.call_args.args
        self.assertCountEqual(recipients, [self.manager, self.repair])
        self.assertEqual(kind, services.notifications.MACHINE_WARNING)
        self.assertEqual(notify.call_args.kwargs["machine"].id, self.machine.id)

    def test_repair_end_saves_the_notes_on_the_visit(self):
        visit = make_visit(self.machine)
        self.set(Machine.REPAIR_START)
        result = self.set(Machine.REPAIR_END, notes="Replaced the pump")
        visit.refresh_from_db()
        self.assertEqual(visit.notes, "Replaced the pump")
        self.assertIsNotNone(visit.completed_at)
        self.assertIsNotNone(result["lastServicedAt"])

    def test_managers_and_super_admins_cannot_change_status(self):
        boss_of_all = make_user(self.store, username="super", role=roles.SUPER_ADMIN)
        for caller in (self.manager, boss_of_all, None):
            with self.assertRaises(NotPermitted):
                services.set_machine_status(caller, self.machine.id, Machine.WARNING)

    def test_repair_staff_from_another_store(self):
        other = make_staff(make_store("Other"), username="other")
        with self.assertRaises(NotFound):
            services.set_machine_status(other, self.machine.id, Machine.WARNING)

    def test_machine_not_found(self):
        with self.assertRaises(NotFound):
            services.set_machine_status(self.repair, uuid4(), Machine.WARNING)

    def test_retired_machine(self):
        services.retire_machine(self.repair, self.machine.id, "Removed from the store")
        self.assertRefused(Conflict, "machine_retired", Machine.WARNING)

    def test_invalid_status(self):
        self.assertRefused(InvalidInput, "status_invalid", "broken")

    def test_repair_end_without_repair_start(self):
        self.assertRefused(Conflict, "repair_not_started", Machine.REPAIR_END, notes="Fixed it")

    def test_repair_end_needs_notes(self):
        self.set(Machine.REPAIR_START)
        self.assertRefused(InvalidInput, "notes_required", Machine.REPAIR_END)

    def test_notes_too_long(self):
        self.assertRefused(InvalidInput, "notes_too_long", Machine.WARNING, notes="x" * 1001)


class EnforceStatusShutdownsTests(TestCase):
    def setUp(self):
        self.store = make_store()  # the first store made is this node's store
        self.repair = make_staff(self.store)

    def test_warning_machine_shuts_down_when_its_time_runs_out(self):
        machine = warning_machine(self.store, 91)
        with mock.patch.object(services.notifications, "notify") as notify:
            shut_down = services.enforce_status_shutdowns()

        self.assertEqual(shut_down, [machine.id])
        machine.refresh_from_db()
        self.assertTrue(machine.is_shut_down)
        self.assertFalse(services.can_fill_orders(machine))
        log = machine.status_log.get()
        self.assertEqual(log.source, MachineStatusLog.AUTO_SHUTDOWN)
        self.assertEqual((log.previous_status, log.new_status), (Machine.WARNING, Machine.WARNING))
        self.assertEqual(notify.call_args.args[0], [self.repair])

    def test_machine_with_time_left_keeps_running(self):
        machine = warning_machine(self.store, 89)
        self.assertEqual(services.enforce_status_shutdowns(), [])
        machine.refresh_from_db()
        self.assertFalse(machine.is_shut_down)

    def test_error_deadline_is_seven_days(self):
        recorded = timezone.now() - 8 * DAY
        machine = make_machine(
            self.store, status=Machine.ERROR, status_recorded_at=recorded, status_timer_started_at=recorded
        )
        self.assertEqual(services.enforce_status_shutdowns(), [machine.id])

    def test_machines_that_are_skipped(self):
        long_ago = timezone.now() - 91 * DAY
        make_machine(self.store, status_recorded_at=long_ago)  # no timer running
        warning_machine(self.store, 91, status=Machine.OUT_OF_ORDER)  # already can't fill orders
        warning_machine(self.store, 91, is_shut_down=True)  # already shut down
        warning_machine(self.store, 91, is_active=False, is_shut_down=True)  # retired
        self.assertEqual(services.enforce_status_shutdowns(), [])
        self.assertEqual(MachineStatusLog.objects.count(), 0)

    def test_only_shuts_a_machine_down_once(self):
        warning_machine(self.store, 91)
        self.assertEqual(len(services.enforce_status_shutdowns()), 1)
        self.assertEqual(services.enforce_status_shutdowns(), [])

    def test_checking_one_machine_or_one_store(self):
        mine = warning_machine(self.store, 91)
        theirs = warning_machine(make_store("Other"), 91)
        self.assertEqual(services.enforce_status_shutdowns(store_id=self.store.id), [mine.id])
        self.assertEqual(services.enforce_status_shutdowns(machine_id=theirs.id), [theirs.id])

    def test_machine_not_found(self):
        with self.assertRaises(NotFound):
            services.enforce_status_shutdowns(machine_id=uuid4())

    def test_the_sweep_queues_a_check_for_a_deadline_under_a_minute_away(self):
        started = timezone.now() - 90 * DAY + timedelta(seconds=30)  # 30 seconds left
        machine = make_machine(
            self.store, status=Machine.WARNING, status_recorded_at=started, status_timer_started_at=started
        )
        with mock.patch.object(services, "_queue_shutdown_check") as queue:
            self.assertEqual(services.enforce_status_shutdowns(), [])
        queue.assert_called_once_with(machine.id, services.shutdown_deadline(machine))

    def test_a_short_warning_limit_queues_a_check_right_away(self):
        machine = make_machine(self.store, max_warning_duration=timedelta(seconds=30))
        with mock.patch.object(services, "_queue_shutdown_check") as queue, self.captureOnCommitCallbacks(execute=True):
            services.set_machine_status(self.repair, machine.id, Machine.WARNING)
        queue.assert_called_once()

    def test_the_job_sweeps_this_nodes_store(self):
        mine = warning_machine(self.store, 91)
        warning_machine(make_store("Other"), 91)
        self.assertEqual(tasks.enforce_status_shutdowns(), [str(mine.id)])
        self.assertEqual(tasks.enforce_status_shutdowns(machine_id=str(uuid4())), [])
