"""Tests for the machine table's database rules."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase

from common.testing import make_store
from maintenance.models import MACHINE_STATUSES
from maintenance.tests.factories import make_machine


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
