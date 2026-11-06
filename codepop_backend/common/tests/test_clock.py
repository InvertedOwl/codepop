from django.test import SimpleTestCase

from common.clock import HybridLogicalClock
from common.geo import haversine_miles
from common.ids import deterministic_uuid


class ClockTests(SimpleTestCase):
    def test_versions_increase_even_if_wall_clock_goes_back(self):
        times = iter([1000, 1000, 900, 2000])
        clock = HybridLogicalClock(lambda: next(times))
        versions = [clock.now() for _ in range(4)]
        self.assertEqual(versions, sorted(set(versions)))

    def test_observe_moves_past_remote_versions(self):
        clock = HybridLogicalClock(lambda: 1)
        clock.observe(10**12)
        self.assertGreater(clock.now(), 10**12)


class GeoAndIdTests(SimpleTestCase):
    def test_haversine_logan_to_salt_lake(self):
        self.assertAlmostEqual(haversine_miles(41.737, -111.834, 40.760, -111.891), 67.6, delta=1)

    def test_deterministic_uuid_is_stable(self):
        self.assertEqual(deterministic_uuid("t", 1, "a"), deterministic_uuid("t", 1, "a"))
        self.assertNotEqual(deterministic_uuid("t", 1, "a"), deterministic_uuid("u", 1, "a"))
