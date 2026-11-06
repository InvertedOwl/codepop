from datetime import UTC, datetime, time

from django.test import TestCase

from common.testing import make_store
from orders.hours import is_open_at, next_opening
from users.models import StoreHours


def utc(*args):
    return datetime(*args, tzinfo=UTC)


class StoreHoursTests(TestCase):
    """Store in America/Denver (UTC-7 in November). 2026-11-02 is a Monday."""

    def setUp(self):
        self.store = make_store(hours=None)
        StoreHours(store=self.store, day_of_week=0, open_time=time(7), close_time=time(22)).save()  # Mon
        StoreHours(store=self.store, day_of_week=1, open_time=time(18), close_time=time(1)).save()  # Tue, past midnight

    def test_regular_day(self):
        self.assertTrue(is_open_at(self.store, utc(2026, 11, 2, 15)))  # Mon 08:00 local
        self.assertFalse(is_open_at(self.store, utc(2026, 11, 3, 6)))  # Mon 23:00 local

    def test_closing_after_midnight_counts_toward_the_previous_day(self):
        self.assertTrue(is_open_at(self.store, utc(2026, 11, 4, 7, 30)))  # Wed 00:30 local, Tue's row
        self.assertFalse(is_open_at(self.store, utc(2026, 11, 4, 9)))  # Wed 02:00 local

    def test_day_without_a_row_is_closed_and_next_opening_skips_it(self):
        self.assertFalse(is_open_at(self.store, utc(2026, 11, 5, 18)))  # Thu
        opens = next_opening(self.store, utc(2026, 11, 5, 18))
        self.assertEqual(opens.astimezone(UTC), utc(2026, 11, 9, 14))  # next Monday 07:00 local
