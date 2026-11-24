"""Tests for ImportMaintenanceCSV, including the 10,000-rows-in-2-seconds requirement."""

import os
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.utils import timezone

from common.errors import InvalidInput, NotPermitted
from common.models import CsvImport
from common.testing import make_store, make_user
from maintenance.models import Machine, MachineStatusLog
from maintenance.services import import_maintenance_csv
from maintenance.tests.factories import maintenance_csv, make_machine, make_staff, make_visit
from users import roles
from users.models import StaffAssignment

DAY = timedelta(days=1)
DENVER = ZoneInfo("America/Denver")  # the test stores' time zone


class ImportMaintenanceCsvTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)
        self.address = self.store.address
        self.today = timezone.now().astimezone(DENVER).date()

    def day(self, days_ago, hour=9):
        """A status_date this many days ago, as the file writes it (the store's local time)."""
        return f"{self.today - days_ago * DAY} {hour:02d}:00"

    def run_import(self, rows, caller=None, **kwargs):
        return import_maintenance_csv(caller or self.repair, maintenance_csv(rows, **kwargs))

    def row(self, status, days_ago=1, machine_type="soda_dispenser", operational="2025-01-15", **kwargs):
        return (kwargs.get("address", self.address), machine_type, operational, self.day(days_ago), status)

    def errors_of(self, rows):
        """Import a file that should fail. Returns its errors as (line, field)."""
        machines = Machine.objects.count()
        result = self.run_import(rows)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(Machine.objects.count(), machines)
        return [(e["line"], e["field"]) for e in result["errors"]]

    def test_new_machine_gets_its_history_and_newest_status(self):
        result = self.run_import([self.row("warning", 10), self.row("normal", 30), self.row("error", 2)])
        self.assertEqual(
            (result["status"], result["rowsRead"], result["rowsWritten"], result["machinesCreated"]),
            ("succeeded", 3, 3, 1),
        )
        machine = Machine.objects.get()
        self.assertEqual((machine.store, machine.machine_type), (self.store, "soda_dispenser"))
        self.assertEqual(machine.operational_since, date(2025, 1, 15))
        self.assertEqual(machine.status, Machine.ERROR)
        # The warning started the timer, and the error kept it running.
        self.assertEqual(machine.status_timer_started_at.astimezone(DENVER).date(), self.today - 10 * DAY)
        self.assertLess(machine.service_due_by, timezone.now())  # running since 2025 with no service on file
        self.assertEqual(machine.visits.count(), 1)

        log = list(machine.status_log.order_by("created_at").values_list("previous_status", "new_status", "source"))
        self.assertEqual(
            log,
            [(None, "normal", "csv_import"), ("normal", "warning", "csv_import"), ("warning", "error", "csv_import")],
        )
        self.assertEqual(machine.status_log.first().csv_import_id, result["id"])
        self.assertEqual(CsvImport.objects.get().import_type, CsvImport.MAINTENANCE)

    def test_hyphen_status_codes_are_saved_with_underscores(self):
        self.run_import([self.row("repair-start", 3), self.row("repair-end", 2), self.row("out-of-order", 1)])
        machine = Machine.objects.get()
        self.assertEqual(machine.status, Machine.OUT_OF_ORDER)
        self.assertEqual(machine.last_serviced_at.astimezone(DENVER).date(), self.today - 2 * DAY)
        self.assertEqual(machine.service_due_by, machine.last_serviced_at + machine.max_service_interval)

    def test_status_date_without_a_time_or_with_a_zone(self):
        day = (self.today - 3 * DAY).isoformat()
        rows = [
            (self.address, "soda_dispenser", "2025-01-15", day, "warning"),
            (self.address, "syrup_pump", "2025-01-15", f"{day}T12:00:00Z", "warning"),
        ]
        self.assertEqual(self.run_import(rows)["status"], "succeeded")
        midnight = Machine.objects.get(machine_type="soda_dispenser").status_recorded_at
        self.assertEqual(
            midnight.astimezone(DENVER), datetime.combine(self.today - 3 * DAY, datetime.min.time(), DENVER)
        )
        noon_utc = Machine.objects.get(machine_type="syrup_pump").status_recorded_at
        self.assertEqual(noon_utc.astimezone(ZoneInfo("UTC")).hour, 12)

    def test_existing_machine_is_updated_and_older_rows_only_add_history(self):
        recorded = timezone.now() - 5 * DAY
        machine = make_machine(self.store, operational_since=date(2025, 1, 15), status_recorded_at=recorded)
        result = self.run_import([self.row("warning", 20), self.row("schedule_service", 1)])

        self.assertEqual((result["machinesCreated"], result["machinesUpdated"]), (0, 1))
        machine.refresh_from_db()
        self.assertEqual(machine.status, Machine.SCHEDULE_SERVICE)
        self.assertIsNone(machine.status_timer_started_at)  # the old warning row did not start the timer
        self.assertEqual(machine.status_log.count(), 2)
        self.assertEqual(Machine.objects.count(), 1)

    def test_repair_end_completes_the_open_visit(self):
        machine = make_machine(self.store, operational_since=date(2025, 1, 15), status=Machine.REPAIR_START)
        machine.status_recorded_at = timezone.now() - 3 * DAY
        machine.save()
        visit = make_visit(machine)
        self.run_import([self.row("repair-end", 1)])
        visit.refresh_from_db()
        self.assertIsNotNone(visit.completed_at)
        self.assertEqual(machine.visits.filter(completed_at__isnull=True).count(), 1)  # the next service

    def test_the_same_file_twice_adds_nothing(self):
        rows = [self.row("warning", 10), self.row("error", 2), self.row("normal", 4, machine_type="ice_machine")]
        self.run_import(rows)
        result = self.run_import(rows)
        self.assertEqual(
            (result["status"], result["rowsWritten"], result["rowsSkipped"], result["machinesCreated"]),
            ("succeeded", 0, 3, 0),
        )
        self.assertEqual(MachineStatusLog.objects.count(), 3)
        self.assertEqual(Machine.objects.count(), 2)

    def test_row_errors_are_reported_by_line_and_nothing_is_saved(self):
        tomorrow = (self.today + 2 * DAY).isoformat()
        rows = [
            self.row("warning"),  # line 2 is fine
            self.row("warning", address="1 Nowhere Rd"),
            self.row("warning", machine_type="toaster"),
            self.row("warning", operational=tomorrow),
            (self.address, "soda_dispenser", "2025-01-15", f"{tomorrow} 09:00", "warning"),
            (self.address, "soda_dispenser", "2025-01-15", "2024-12-31 09:00", "warning"),
            (self.address, "soda_dispenser", "2025-01-15", "last tuesday", "warning"),
            self.row("broken"),
            (self.address, "soda_dispenser", "01/15/2025", self.day(1), "warning"),
        ]
        found = self.errors_of(rows)
        self.assertEqual(
            found,
            [
                (3, "store_address"),
                (4, "machine_type"),
                (5, "operational_date"),
                (6, "status_date"),
                (7, "status_date"),
                (8, "status_date"),
                (9, "status"),
                (10, "operational_date"),
            ],
        )
        self.assertEqual(MachineStatusLog.objects.count(), 0)
        self.assertEqual(CsvImport.objects.get().status, CsvImport.FAILED)

    def test_a_date_that_does_not_exist_is_a_row_error(self):
        rows = [(self.address, "soda_dispenser", "2025-01-15", "2025-02-30 09:00", "warning")]
        self.assertEqual(self.errors_of(rows), [(2, "status_date")])

    def test_repair_end_needs_a_repair_start_before_it(self):
        self.assertEqual(self.errors_of([self.row("normal", 3), self.row("repair-end", 1)]), [(3, "status")])

    def test_retired_machine_is_rejected(self):
        make_machine(self.store, operational_since=date(2025, 1, 15), is_active=False, is_shut_down=True)
        self.assertEqual(self.errors_of([self.row("warning")]), [(2, "machine_type")])

    def test_stores_outside_the_callers_scope_are_rejected(self):
        other = make_store("Other")
        self.assertEqual(self.errors_of([self.row("warning", address=other.address)]), [(2, "store_address")])
        boss_of_all = make_user(self.store, username="super", role=roles.SUPER_ADMIN)
        result = self.run_import([self.row("warning", address=other.address)], caller=boss_of_all)
        self.assertEqual(result["status"], "succeeded")

    def test_file_problems_save_nothing(self):
        def refused(code, upload):
            with self.assertRaises(InvalidInput) as ctx:
                import_maintenance_csv(self.repair, upload)
            self.assertEqual(ctx.exception.code, code)

        refused("no_file", None)
        refused("not_csv", maintenance_csv([self.row("warning")], name="machines.xlsx"))
        refused("header_wrong", maintenance_csv([self.row("warning")], header=["store", "type", "date"]))
        refused("too_many_rows", maintenance_csv([self.row("warning")] * 10_001))
        self.assertEqual(CsvImport.objects.count(), 0)

    def test_who_cannot_import(self):
        manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        for caller in (manager, None):
            with self.assertRaises(NotPermitted):
                import_maintenance_csv(caller, maintenance_csv([self.row("warning")]))


class ImportMaintenancePerformanceTests(TestCase):
    """Requirements: parse, validate, and store CSV files of up to 10,000 records within 2 seconds.

    The 2 s limit is checked on a developer machine. Shared CI runners (GitLab sets CI=true) are
    several times slower and vary from run to run, so CI checks a looser limit that still catches a
    real slow-down, such as a query per row.
    """

    LIMIT_SECONDS = 8.0 if os.environ.get("CI") else 2.0

    def test_ten_thousand_rows_in_under_two_seconds(self):
        stores = [make_store()] + [make_store(f"Store {n}") for n in range(1, 5)]
        repair = make_user(stores[0], username="repair", role=roles.REPAIR_STAFF)
        for store in stores:
            StaffAssignment(user=repair, store=store).save()
        start = timezone.now().astimezone(DENVER).replace(microsecond=0) - 600 * DAY
        statuses = ["normal", "warning", "error", "repair-start", "repair-end", "schedule-service", "out-of-order"]
        # 5 stores x 4 machine types = 20 machines, 500 status changes each.
        rows = [
            (store.address, machine_type, "2024-01-01", (start + n * DAY).strftime("%Y-%m-%d %H:%M"), status)
            for store in stores
            for machine_type in ("soda_dispenser", "syrup_pump", "cream_dispenser", "ice_machine")
            for n, status in zip(range(500), statuses * 72, strict=False)
        ]
        self.assertEqual(len(rows), 10_000)

        started = time.perf_counter()
        result = import_maintenance_csv(repair, maintenance_csv(rows))
        elapsed = time.perf_counter() - started
        self.assertEqual(
            (result["status"], result["rowsWritten"], result["machinesCreated"]), ("succeeded", 10_000, 20)
        )
        self.assertEqual(MachineStatusLog.objects.count(), 10_000)
        self.assertLess(elapsed, self.LIMIT_SECONDS, f"10,000-row import took {elapsed:.2f} s")

        # A second import of the same file skips every row, just as fast.
        started = time.perf_counter()
        result = import_maintenance_csv(repair, maintenance_csv(rows))
        elapsed = time.perf_counter() - started
        self.assertEqual(result["rowsSkipped"], 10_000)
        self.assertLess(elapsed, self.LIMIT_SECONDS, f"10,000-row re-import took {elapsed:.2f} s")
