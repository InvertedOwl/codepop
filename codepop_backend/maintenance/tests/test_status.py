"""Tests for the status rules, AddMachine, RetireMachine and store_can_fill_orders."""

from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone

from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user
from maintenance import services
from maintenance.models import Machine, MachineStatusLog
from maintenance.tests.factories import make_machine, make_staff, make_visit
from users import roles


class StatusRuleTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.machine = make_machine(self.store)

    def record(self, status, **kwargs):
        return services.record_status(self.machine, status, source=MachineStatusLog.MACHINE, **kwargs)

    def test_warning_starts_timer_and_normal_clears_it(self):
        machine = self.record(Machine.WARNING)
        self.assertIsNotNone(machine.status_timer_started_at)
        machine = self.record(Machine.NORMAL)
        self.assertIsNone(machine.status_timer_started_at)

    def test_error_keeps_warning_timer_and_moves_due_date_earlier(self):
        started = self.record(Machine.WARNING).status_timer_started_at
        machine = self.record(Machine.ERROR)
        self.assertEqual(machine.status_timer_started_at, started)
        self.assertEqual(machine.service_due_by, machine.status_recorded_at + machine.max_error_duration)

    def test_schedule_service_moves_due_date_to_30_days(self):
        machine = self.record(Machine.SCHEDULE_SERVICE)
        self.assertEqual(machine.service_due_by, machine.status_recorded_at + timedelta(days=30))

    def test_open_visit_moves_up_when_the_due_date_moves_earlier(self):
        visit = make_visit(self.machine, scheduled_date=timezone.localdate() + timedelta(days=90))
        machine = self.record(Machine.ERROR)  # due in 7 days now
        visit.refresh_from_db()
        self.assertEqual(visit.scheduled_date, services._local_date(self.store, machine.service_due_by))
        self.assertEqual(machine.visits.count(), 1)

    def test_repair_end_needs_repair_start(self):
        with self.assertRaises(Conflict):
            self.record(Machine.REPAIR_END)

    def test_repair_end_clears_shutdown_and_completes_visit(self):
        self.machine.is_shut_down = True
        self.machine.save()
        visit = make_visit(self.machine)
        self.record(Machine.REPAIR_START)
        machine = self.record(Machine.REPAIR_END, notes="Replaced the pump")

        self.assertFalse(machine.is_shut_down)
        self.assertIsNotNone(machine.last_serviced_at)
        self.assertEqual(machine.service_due_by, machine.last_serviced_at + machine.max_service_interval)
        visit.refresh_from_db()
        self.assertIsNotNone(visit.completed_at)
        self.assertEqual(visit.notes, "Replaced the pump")
        # A new visit is made for the new due date.
        self.assertEqual(machine.visits.filter(completed_at__isnull=True).count(), 1)

    def test_every_change_adds_a_log_row(self):
        self.record(Machine.WARNING)
        self.record(Machine.ERROR)
        log = list(self.machine.status_log.order_by("created_at").values_list("previous_status", "new_status"))
        self.assertEqual(log, [(Machine.NORMAL, Machine.WARNING), (Machine.WARNING, Machine.ERROR)])

    def test_bad_status_is_rejected(self):
        with self.assertRaises(InvalidInput):
            self.record("broken")

    def test_retired_machine_cannot_change(self):
        self.machine.is_active = False
        self.machine.save()
        with self.assertRaises(Conflict):
            self.record(Machine.WARNING)

    def test_can_fill_orders(self):
        now = timezone.now()
        self.assertTrue(services.can_fill_orders(self.machine, now))
        self.machine.status = Machine.OUT_OF_ORDER
        self.assertFalse(services.can_fill_orders(self.machine, now))
        self.machine.status = Machine.WARNING
        self.machine.status_timer_started_at = now - timedelta(days=91)
        self.assertFalse(services.can_fill_orders(self.machine, now))  # warning time ran out


class AddMachineTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)

    def add(self, caller=None, **kwargs):
        args = {"store_id": self.store.id, "machine_type": "soda_dispenser", "operational_since": date(2025, 1, 1)}
        args.update(kwargs)
        return services.add_machine(caller or self.repair, **args)

    def test_adds_machine_with_log_and_first_visit(self):
        machine, visit = self.add()
        self.assertEqual(machine.status, Machine.NORMAL)
        self.assertEqual(machine.status_log.get().changed_by, self.repair)
        self.assertEqual(visit.assigned_to, self.repair)
        self.assertEqual(visit.scheduled_date, services._local_date(self.store, machine.service_due_by))

    def test_only_repair_staff_can_add(self):
        manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        with self.assertRaises(NotPermitted):
            self.add(caller=manager)

    def test_repair_staff_from_another_store_cannot_add(self):
        other = make_staff(make_store("Other"), username="other")
        with self.assertRaises(NotPermitted):
            self.add(caller=other)

    def test_inactive_store(self):
        self.store.is_active = False
        self.store.save()
        with self.assertRaises(NotFound):
            self.add()

    def test_unknown_machine_type(self):
        with self.assertRaises(InvalidInput):
            self.add(machine_type="toaster")

    def test_operational_date_in_future(self):
        with self.assertRaises(InvalidInput):
            self.add(operational_since=timezone.localdate() + timedelta(days=1))

    def test_duration_must_be_more_than_zero(self):
        with self.assertRaises(InvalidInput):
            self.add(max_error_duration=timedelta(0))

    def test_machine_already_exists(self):
        self.add()
        with self.assertRaises(Conflict):
            self.add()


class RetireMachineTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)
        self.machine = make_machine(self.store)
        self.visit = make_visit(self.machine)

    def test_retires_machine_and_cancels_visits(self):
        machine, canceled = services.retire_machine(self.repair, self.machine.id, "Replaced with a new one")
        self.assertFalse(machine.is_active)
        self.assertTrue(machine.is_shut_down)
        self.assertEqual(canceled, [self.visit.id])
        self.visit.refresh_from_db()
        self.assertIsNotNone(self.visit.canceled_at)
        self.assertIn("Replaced with a new one", self.visit.notes)

    def test_super_admin_can_retire(self):
        boss = make_user(self.store, username="super", role=roles.SUPER_ADMIN)
        machine, _ = services.retire_machine(boss, self.machine.id, "Removed from the store")
        self.assertFalse(machine.is_active)

    def test_manager_cannot_retire(self):
        manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        with self.assertRaises(NotPermitted):
            services.retire_machine(manager, self.machine.id, "Removed from the store")

    def test_reason_too_short(self):
        with self.assertRaises(InvalidInput):
            services.retire_machine(self.repair, self.machine.id, "old")

    def test_machine_not_found(self):
        other = make_staff(make_store("Other"), username="other")
        with self.assertRaises(NotFound):
            services.retire_machine(other, self.machine.id, "Removed from the store")

    def test_already_retired(self):
        services.retire_machine(self.repair, self.machine.id, "Removed from the store")
        with self.assertRaises(Conflict):
            services.retire_machine(self.repair, self.machine.id, "Removed from the store")


class StoreCanFillOrdersTests(TestCase):
    def setUp(self):
        self.store = make_store()

    def test_store_with_no_machines(self):
        self.assertFalse(services.store_can_fill_orders(self.store.id))

    def test_retired_machines_do_not_count(self):
        make_machine(self.store, is_active=False, is_shut_down=True)
        self.assertFalse(services.store_can_fill_orders(self.store.id))

    def test_store_with_a_working_machine(self):
        make_machine(self.store, status=Machine.OUT_OF_ORDER)
        make_machine(self.store, machine_type="syrup_pump")
        self.assertTrue(services.store_can_fill_orders(self.store.id))

    def test_store_with_no_working_machines(self):
        make_machine(self.store, status=Machine.OUT_OF_ORDER)
        make_machine(self.store, machine_type="syrup_pump", is_shut_down=True)
        self.assertFalse(services.store_can_fill_orders(self.store.id))
