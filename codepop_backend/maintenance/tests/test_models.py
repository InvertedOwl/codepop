"""Tests for the machine table's database rules."""

from datetime import timedelta
from uuid import uuid4

from django.db import DatabaseError, IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from common.testing import make_store, make_user
from maintenance.models import MACHINE_STATUSES
from maintenance.tests.factories import make_machine, make_status_log, make_visit


class MachineModelTests(TestCase):
    def setUp(self):
        self.store = make_store()

    def test_new_machine_uses_defaults(self):
        machine = make_machine(self.store)
        self.assertTrue(machine.is_active)
        self.assertFalse(machine.is_shut_down)
        self.assertIsNone(machine.last_serviced_at)
        self.assertIsNone(machine.status_timer_started_at)
        self.assertEqual(machine.max_warning_duration, timedelta(days=90))
        self.assertEqual(machine.max_error_duration, timedelta(days=7))
        self.assertEqual(machine.max_service_interval, timedelta(days=180))

    def test_every_status_can_be_saved(self):
        for status in MACHINE_STATUSES:
            make_machine(self.store, status=status)

    def test_bad_status_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_machine(self.store, status="broken")

    def test_durations_must_be_more_than_zero(self):
        for field in ("max_warning_duration", "max_error_duration", "max_service_interval"):
            with self.subTest(field=field):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    make_machine(self.store, **{field: timedelta(0)})


class MaintenanceScheduleModelTests(TestCase):
    def setUp(self):
        self.machine = make_machine(make_store())

    def test_new_visit_is_open(self):
        visit = make_visit(self.machine)
        self.assertIsNone(visit.completed_at)
        self.assertIsNone(visit.canceled_at)
        self.assertIsNone(visit.assigned_to)

    def test_visit_cannot_be_completed_and_canceled(self):
        now = timezone.now()
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_visit(self.machine, completed_at=now, canceled_at=now)


class MachineStatusLogModelTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.machine = make_machine(self.store)

    def test_first_entry_has_no_previous_status(self):
        log = make_status_log(self.machine)
        self.assertIsNone(log.previous_status)

    def test_bad_status_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_status_log(self.machine, new_status="broken")

    def test_bad_source_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_status_log(self.machine, source="robot")

    def test_csv_import_needs_an_import_id(self):
        make_status_log(self.machine, source="csv_import", csv_import_id=uuid4())
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_status_log(self.machine, source="csv_import")

    def test_only_csv_import_has_an_import_id(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_status_log(self.machine, source="machine", csv_import_id=uuid4())

    def test_repair_staff_needs_a_user(self):
        make_status_log(self.machine, source="repair_staff", changed_by=make_user(self.store))
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_status_log(self.machine, source="repair_staff")

    def test_rows_cannot_be_updated(self):
        log = make_status_log(self.machine)
        with self.assertRaises(DatabaseError), transaction.atomic():
            type(log).objects.filter(id=log.id).update(new_status="error")

    def test_rows_cannot_be_deleted(self):
        log = make_status_log(self.machine)
        with self.assertRaises(PermissionError):
            log.delete()
        with self.assertRaises(DatabaseError), transaction.atomic():
            type(log).objects.filter(id=log.id).delete()
