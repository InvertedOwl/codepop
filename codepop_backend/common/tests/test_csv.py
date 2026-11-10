import time

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase
from rest_framework import serializers

from common.csv import CsvRowError, finish_import, read_csv, start_import, validate_rows
from common.errors import InvalidInput
from common.models import CsvImport
from common.testing import make_store

HEADER = ["store_address", "supply_item", "date", "quantity_used"]
HEADER_LINE = ",".join(HEADER) + "\n"


class UsageRow(serializers.Serializer):
    store_address = serializers.CharField()
    supply_item = serializers.CharField()
    date = serializers.DateField()
    quantity_used = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)


class ReadCsvTests(SimpleTestCase):
    def test_rows_keep_their_file_line_numbers(self):
        text = HEADER_LINE + "1 Main St,Coke,2026-10-01,3\n\n1 Main St,Sprite,2026-10-01,4\n"
        rows, errors = read_csv(text.encode(), HEADER)
        self.assertEqual(errors, [])
        self.assertEqual([line for line, _ in rows], [2, 4])
        self.assertEqual(rows[0][1]["supply_item"], "Coke")

    def test_byte_order_mark_and_spaces_in_header_are_ignored(self):
        rows, _ = read_csv(
            ("﻿" + " store_address, supply_item,date,quantity_used\nA,B,2026-10-01,1\n").encode(), HEADER
        )
        self.assertEqual(len(rows), 1)

    def test_wrong_number_of_values_is_a_line_error(self):
        _, errors = read_csv(HEADER_LINE + "A,B,2026-10-01\n", HEADER)
        self.assertEqual(errors, [{"line": 2, "field": "", "message": "Expected 4 values, found 3."}])

    def test_file_level_problems_raise(self):
        cases = [
            (None, "no_file"),
            (SimpleUploadedFile("usage.xlsx", b"x"), "not_csv"),
            (b"\xff\xfe\x00bad", "not_csv"),
            ("a,b\n1,2\n", "header_wrong"),
            ("", "header_wrong"),
            (b"x" * (5 * 1024 * 1024 + 1), "file_too_large"),
            (HEADER_LINE + "A,B,2026-10-01,1\n" * 10_001, "too_many_rows"),
        ]
        for upload, code in cases:
            with self.subTest(code=code), self.assertRaises(InvalidInput) as ctx:
                read_csv(upload, HEADER)
            self.assertEqual(ctx.exception.code, code)

    def test_ten_thousand_rows_read_in_under_two_seconds(self):
        # LLD target for a whole import is 2 s; reading alone must leave most of that for the checks.
        text = HEADER_LINE + "1 Main St,Coke,2026-10-01,3\n" * 10_000
        started = time.perf_counter()
        rows, _ = read_csv(SimpleUploadedFile("usage.csv", text.encode()), HEADER)
        self.assertEqual(len(rows), 10_000)
        self.assertLess(time.perf_counter() - started, 2.0)


class ValidateRowsTests(SimpleTestCase):
    def test_serializer_errors_become_line_field_messages(self):
        rows, _ = read_csv(HEADER_LINE + "A,Coke,2026-10-01,3\nA,Coke,not-a-date,-1\n", HEADER)
        valid, errors = validate_rows(rows, UsageRow)
        self.assertEqual([line for line, _ in valid], [2])
        self.assertEqual({(e["line"], e["field"]) for e in errors}, {(3, "date"), (3, "quantity_used")})

    def test_function_checks_raise_csv_row_error(self):
        def check(row, line):
            if row["supply_item"] != "Coke":
                raise CsvRowError("supply_item", "Unknown supply item.")
            return row

        rows, _ = read_csv(HEADER_LINE + "A,Coke,2026-10-01,3\nA,Mystery,2026-10-01,3\n", HEADER)
        valid, errors = validate_rows(rows, check)
        self.assertEqual(len(valid), 1)
        self.assertEqual(errors, [{"line": 3, "field": "supply_item", "message": "Unknown supply item."}])


class CsvImportRecordTests(TestCase):
    def test_import_starts_validating_and_finishes_succeeded_or_failed(self):
        make_store()
        ok = start_import(None, CsvImport.SUPPLY_USAGE, "usage.csv")
        self.assertEqual(ok.status, CsvImport.VALIDATING)
        self.assertEqual(finish_import(ok, []).status, CsvImport.SUCCEEDED)

        bad = start_import(None, CsvImport.MAINTENANCE, "machines.csv")
        finish_import(bad, [{"line": 5, "field": "status", "message": "x"}, {"line": 2, "field": "", "message": "y"}])
        bad.refresh_from_db()
        self.assertEqual(bad.status, CsvImport.FAILED)
        self.assertEqual([e["line"] for e in bad.errors], [2, 5])

    def test_a_failed_import_must_have_errors(self):
        make_store()
        with self.assertRaises(IntegrityError), transaction.atomic():
            CsvImport(import_type=CsvImport.SUPPLY_USAGE, file_name="a.csv", status=CsvImport.FAILED).save()

    def test_import_type_is_checked(self):
        make_store()
        with self.assertRaises(IntegrityError), transaction.atomic():
            CsvImport(import_type="orders", file_name="a.csv").save()
