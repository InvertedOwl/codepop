"""Tests for SendMaintenanceAlerts."""

from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from common.testing import make_store
from maintenance import services, tasks
from maintenance.models import Machine
from maintenance.tests.factories import make_machine, make_staff, make_visit
from notifications import services as notifications
from users import roles

DAY = timedelta(days=1)


class SendMaintenanceAlertsTests(TestCase):
    def setUp(self):
        self.store = make_store()  # the first store made is this node's store
        self.repair = make_staff(self.store)
        self.manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        self.now = timezone.now()

    def send(self, **kwargs):
        """Run the job and return (sent counts, [(alert kind, recipients), ...])."""
        with mock.patch.object(services.notifications, "notify") as notify:
            sent = services.send_maintenance_alerts(**kwargs)
        return sent, [(call.kwargs["alert_kind"], call.args[0]) for call in notify.call_args_list]

    def machine(self, due_in_days=100, **extra):
        return make_machine(self.store, service_due_by=self.now + due_in_days * DAY, **extra)

    def warning(self, days_in_warning, **extra):
        started = self.now - days_in_warning * DAY
        extra.setdefault("status", Machine.WARNING)
        return self.machine(status_recorded_at=started, status_timer_started_at=started, **extra)

    def test_nothing_to_send(self):
        self.machine()  # due in 100 days
        self.warning(10)  # 80 days left
        sent, calls = self.send()
        self.assertEqual(sent, dict.fromkeys(notifications.ALERT_KINDS, 0))
        self.assertEqual(calls, [])

    def test_upcoming_service_goes_to_repair_staff(self):
        self.machine(due_in_days=5)
        sent, calls = self.send()
        self.assertEqual(sent[notifications.SERVICE_UPCOMING], 1)
        self.assertEqual(calls, [(notifications.SERVICE_UPCOMING, [self.repair])])

    def test_overdue_service_also_goes_to_managers(self):
        self.machine(due_in_days=-2)
        sent, calls = self.send()
        self.assertEqual(sent[notifications.SERVICE_OVERDUE], 2)
        kind, recipients = calls[0]
        self.assertEqual(kind, notifications.SERVICE_OVERDUE)
        self.assertCountEqual(recipients, [self.repair, self.manager])

    def test_warning_with_under_a_quarter_of_its_time_left(self):
        self.warning(70)  # 20 of 90 days left: under a quarter
        sent, calls = self.send()
        self.assertEqual(calls, [(notifications.WARNING_EXPIRING, [self.repair])])
        self.assertEqual(sent[notifications.WARNING_EXPIRING], 1)

    def test_error_uses_a_quarter_of_the_error_limit(self):
        recorded = self.now - 6 * DAY  # 1 of 7 days left
        self.machine(status=Machine.ERROR, status_recorded_at=recorded, status_timer_started_at=recorded)
        _, calls = self.send()
        self.assertEqual([kind for kind, _ in calls], [notifications.WARNING_EXPIRING])

    def test_shut_down_machine_has_no_countdown_alert(self):
        self.warning(95, is_shut_down=True)
        _, calls = self.send()
        self.assertEqual(calls, [])

    def test_alert_goes_to_the_visit_owner_when_there_is_one(self):
        riley = make_staff(self.store, username="riley")
        make_visit(self.machine(due_in_days=3), assigned_to=riley)
        _, calls = self.send()
        self.assertEqual(calls, [(notifications.SERVICE_UPCOMING, [riley])])

    def test_repeats_are_skipped(self):
        self.machine(due_in_days=-2)
        with mock.patch.object(services.notifications, "recently_notified", return_value=True) as recently:
            sent, calls = self.send()
        self.assertEqual(calls, [])
        self.assertEqual(sum(sent.values()), 0)
        self.assertTrue(recently.call_args.kwargs["unread_only"])
        day_ago = self.now - timedelta(hours=24)
        self.assertAlmostEqual(recently.call_args.kwargs["since"], day_ago, delta=timedelta(minutes=1))

    def test_retired_machines_and_other_stores_are_left_out(self):
        self.machine(due_in_days=-2, is_active=False, is_shut_down=True)
        make_machine(make_store("Other"), service_due_by=self.now - DAY)
        _, calls = self.send(store_id=self.store.id)
        self.assertEqual(calls, [])

    def test_store_with_no_repair_staff_is_logged(self):
        other = make_store("Other")
        make_machine(other, service_due_by=self.now + DAY)
        with self.assertLogs("codepop.maintenance", level="WARNING") as logs:
            sent, _ = self.send(store_id=other.id)
        self.assertIn("no repair staff", logs.output[0])
        self.assertEqual(sum(sent.values()), 0)

    def test_the_job_covers_this_nodes_store(self):
        self.machine(due_in_days=5)
        make_machine(make_store("Other"), service_due_by=self.now - DAY)
        sent = tasks.send_maintenance_alerts()
        self.assertEqual(sent, {**dict.fromkeys(notifications.ALERT_KINDS, 0), notifications.SERVICE_UPCOMING: 1})
