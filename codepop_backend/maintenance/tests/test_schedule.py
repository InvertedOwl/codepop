"""Tests for GetMaintenanceSchedule, ScheduleMaintenance and CancelMaintenance."""

from datetime import timedelta
from unittest import mock
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from catalog.services import store_today
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user
from maintenance import services
from maintenance.models import Machine
from maintenance.tests.factories import make_machine, make_staff, make_visit
from users import roles

DAY = timedelta(days=1)


class ScheduleTestCase(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)
        self.manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        self.boss_of_all = make_user(self.store, username="super", role=roles.SUPER_ADMIN)
        self.now = timezone.now()
        self.today = store_today(self.store)
        self.machine = make_machine(self.store, service_due_by=self.now + 30 * DAY)

    def assertRefused(self, exc, code, call, *args, **kwargs):  # noqa: N802
        with self.assertRaises(exc) as ctx:
            call(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)


class GetMaintenanceScheduleTests(ScheduleTestCase):
    def ids(self, caller=None, **kwargs):
        return [v["id"] for v in services.get_maintenance_schedule(caller or self.repair, **kwargs)["visits"]]

    def test_most_urgent_visits_come_first(self):
        routine = make_visit(self.machine, scheduled_date=self.today + 20 * DAY)
        broken = make_machine(self.store, status=Machine.OUT_OF_ORDER, service_due_by=self.now + 60 * DAY)
        urgent = make_visit(broken, scheduled_date=self.today + 25 * DAY)
        overdue_machine = make_machine(self.store, service_due_by=self.now - DAY)
        late = make_visit(overdue_machine, scheduled_date=self.today + 2 * DAY)
        self.assertEqual(self.ids(), [urgent.id, late.id, routine.id])

    def test_visit_details(self):
        visit = make_visit(self.machine, assigned_to=self.repair, notes="Bring a new filter")
        result = services.get_maintenance_schedule(self.manager)["visits"][0]
        self.assertEqual(result["id"], visit.id)
        self.assertEqual(result["assignedToUsername"], self.repair.username)
        self.assertEqual(result["notes"], "Bring a new filter")
        self.assertEqual(result["machine"]["id"], self.machine.id)
        self.assertTrue(result["machine"]["canFillOrders"])
        self.assertEqual(result["store"]["name"], self.store.name)

    def test_closed_visits_and_retired_machines_only_with_include_completed(self):
        open_visit = make_visit(self.machine)
        done = make_visit(self.machine, completed_at=self.now)
        canceled = make_visit(self.machine, canceled_at=self.now)
        retired = make_visit(make_machine(self.store, is_active=False, is_shut_down=True))
        self.assertEqual(self.ids(), [open_visit.id])
        self.assertCountEqual(self.ids(include_completed=True), [open_visit.id, done.id, canceled.id, retired.id])

    def test_date_range_keeps_overdue_visits(self):
        soon = make_visit(self.machine, scheduled_date=self.today + 3 * DAY)
        make_visit(self.machine, scheduled_date=self.today + 20 * DAY)
        overdue = make_visit(make_machine(self.store, service_due_by=self.now - DAY), scheduled_date=self.today - DAY)
        found = self.ids(start_date=self.today, end_date=self.today + 7 * DAY)
        self.assertEqual(found, [overdue.id, soon.id])

    def test_filter_by_repair_staff_member(self):
        other = make_staff(self.store, username="riley")
        mine = make_visit(self.machine, assigned_to=self.repair)
        make_visit(self.machine, assigned_to=other)
        self.assertEqual(self.ids(assigned_to_user_id=self.repair.id), [mine.id])
        self.assertRefused(
            NotFound, "user_not_found", services.get_maintenance_schedule, self.repair, assigned_to_user_id=uuid4()
        )
        self.assertRefused(
            NotFound,
            "user_not_found",
            services.get_maintenance_schedule,
            self.repair,
            assigned_to_user_id=self.manager.id,
        )

    def test_staff_only_see_their_own_stores(self):
        other_store = make_store("Other")
        mine = make_visit(self.machine)
        theirs = make_visit(make_machine(other_store))
        self.assertEqual(self.ids(caller=self.manager), [mine.id])
        self.assertCountEqual(self.ids(caller=self.boss_of_all), [mine.id, theirs.id])
        self.assertRefused(
            NotFound, "store_not_found", services.get_maintenance_schedule, self.repair, store_id=other_store.id
        )

    def test_invalid_date_range(self):
        self.assertRefused(
            InvalidInput,
            "date_range_invalid",
            services.get_maintenance_schedule,
            self.repair,
            start_date=self.today,
            end_date=self.today - DAY,
        )

    def test_customers_and_guests_cannot_view(self):
        for caller in (make_user(self.store, username="casey"), None):
            with self.assertRaises(NotPermitted):
                services.get_maintenance_schedule(caller)


class ScheduleMaintenanceTests(ScheduleTestCase):
    def schedule(self, caller=None, days=5, **kwargs):
        caller = caller or self.repair
        return services.schedule_maintenance(caller, self.machine.id, self.today + days * DAY, **kwargs)

    def test_new_visit_is_assigned_to_the_caller(self):
        result = self.schedule(notes="Check the valve")
        self.assertEqual(result["scheduledDate"], self.today + 5 * DAY)
        self.assertEqual(result["assignedToUserId"], self.repair.id)
        self.assertEqual(result["notes"], "Check the valve")
        self.assertEqual(self.machine.visits.count(), 1)

    def test_assigning_someone_else_tells_them(self):
        riley = make_staff(self.store, username="riley")
        with mock.patch.object(services.notifications, "notify") as notify:
            self.schedule()  # for yourself: nobody to tell
            result = self.schedule(assigned_to_user_id=riley.id)
        self.assertEqual(result["assignedToUsername"], "riley")
        notify.assert_called_once()
        self.assertEqual(notify.call_args.args[0], [riley])

    def test_move_and_reassign_an_open_visit(self):
        riley = make_staff(self.store, username="riley")
        visit = make_visit(self.machine, assigned_to=self.repair, notes="Old notes")
        result = self.schedule(days=9, visit_id=visit.id, assigned_to_user_id=riley.id)
        visit.refresh_from_db()
        self.assertEqual(result["id"], visit.id)
        self.assertEqual(visit.scheduled_date, self.today + 9 * DAY)
        self.assertEqual(visit.assigned_to, riley)
        self.assertEqual(visit.notes, "Old notes")  # kept when no new notes are sent
        self.assertEqual(self.machine.visits.count(), 1)

    def test_super_admin_schedules_for_the_least_busy_repair_staff(self):
        riley = make_staff(self.store, username="riley")
        make_visit(self.machine, assigned_to=self.repair)
        result = self.schedule(caller=self.boss_of_all)
        self.assertEqual(result["assignedToUserId"], riley.id)

    def test_date_rules(self):
        self.assertRefused(InvalidInput, "date_in_past", self.schedule, days=-1)
        self.assertRefused(InvalidInput, "date_after_due", self.schedule, days=40)
        self.schedule(days=0)  # today is fine

    def test_overdue_machine_can_be_scheduled_from_today(self):
        self.machine.service_due_by = self.now - 3 * DAY
        self.machine.save()
        self.assertEqual(self.schedule(days=2)["scheduledDate"], self.today + 2 * DAY)

    def test_assignee_must_be_repair_staff_for_the_store(self):
        elsewhere = make_staff(make_store("Other"), username="other")
        for user in (self.manager, elsewhere):
            self.assertRefused(InvalidInput, "assignee_invalid", self.schedule, assigned_to_user_id=user.id)

    def test_machine_and_visit_errors(self):
        self.assertRefused(
            NotFound, "machine_not_found", services.schedule_maintenance, self.repair, uuid4(), self.today
        )
        other_machine = make_machine(self.store)
        self.assertRefused(NotFound, "visit_not_found", self.schedule, visit_id=make_visit(other_machine).id)
        done = make_visit(self.machine, completed_at=self.now)
        self.assertRefused(Conflict, "visit_closed", self.schedule, visit_id=done.id)
        self.assertRefused(InvalidInput, "notes_too_long", self.schedule, notes="x" * 1001)

        self.machine.is_active = False
        self.machine.save()
        self.assertRefused(Conflict, "machine_retired", self.schedule)

    def test_who_cannot_schedule(self):
        elsewhere = make_staff(make_store("Other"), username="other")
        self.assertRefused(NotPermitted, "not_permitted", self.schedule, caller=self.manager)
        self.assertRefused(NotFound, "machine_not_found", self.schedule, caller=elsewhere)
        with self.assertRaises(NotPermitted):
            services.schedule_maintenance(None, self.machine.id, self.today)


class CancelMaintenanceTests(ScheduleTestCase):
    REASON = "The part has not arrived yet"

    def setUp(self):
        super().setUp()
        self.visit = make_visit(self.machine, assigned_to=self.repair, notes="Bring a filter")
        self.spare = make_visit(self.machine, scheduled_date=self.today + 3 * DAY)

    def test_cancel_adds_the_reason_to_the_notes(self):
        result = services.cancel_maintenance(self.repair, self.visit.id, self.REASON)
        self.visit.refresh_from_db()
        self.assertIsNotNone(result["canceledAt"])
        self.assertIsNotNone(self.visit.canceled_at)
        self.assertEqual(self.visit.notes, f"Bring a filter\n{self.REASON}")

    def test_cancel_tells_the_person_it_was_assigned_to(self):
        with mock.patch.object(services.notifications, "notify") as notify:
            services.cancel_maintenance(self.boss_of_all, self.visit.id, self.REASON)
        self.assertEqual(notify.call_args.args[0], [self.repair])

    def test_the_only_open_visit_cannot_be_canceled(self):
        services.cancel_maintenance(self.repair, self.spare.id, self.REASON)
        self.assertRefused(
            Conflict, "only_open_visit", services.cancel_maintenance, self.repair, self.visit.id, self.REASON
        )

    def test_visit_errors(self):
        cancel = services.cancel_maintenance
        self.assertRefused(NotFound, "visit_not_found", cancel, self.repair, uuid4(), self.REASON)
        self.assertRefused(InvalidInput, "reason_invalid", cancel, self.repair, self.visit.id, "nope")
        self.assertRefused(InvalidInput, "reason_invalid", cancel, self.repair, self.visit.id, "x" * 501)
        cancel(self.repair, self.spare.id, self.REASON)
        self.assertRefused(Conflict, "visit_closed", cancel, self.repair, self.spare.id, self.REASON)

    def test_who_cannot_cancel(self):
        cancel = services.cancel_maintenance
        elsewhere = make_staff(make_store("Other"), username="other")
        self.assertRefused(NotPermitted, "not_permitted", cancel, self.manager, self.visit.id, self.REASON)
        self.assertRefused(NotFound, "visit_not_found", cancel, elsewhere, self.visit.id, self.REASON)
        with self.assertRaises(NotPermitted):
            cancel(None, self.visit.id, self.REASON)
