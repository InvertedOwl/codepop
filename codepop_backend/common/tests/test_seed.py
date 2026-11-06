from django.core.management import call_command
from django.test import TestCase

from common import seed_data
from common.geo import haversine_miles
from users import roles
from users.models import Region, Store, User


class SeedTests(TestCase):
    """The seed must satisfy the Requirements Document's Test Data section."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0, stdout=_Null())

    def test_seven_regions_each_with_a_hub_and_logistics_manager(self):
        self.assertEqual(Region.objects.count(), 7)
        for region in Region.objects.all():
            self.assertIsNotNone(region.supply_hub)
            self.assertTrue(User.objects.filter(role=roles.LOGISTICS_MANAGER, region=region).exists())

    def test_region_c_has_twenty_stores_each_with_a_manager(self):
        region_c = Store.objects.filter(region__name="C")
        self.assertEqual(region_c.count(), 20)
        for store in Store.objects.all():
            self.assertTrue(store.staff_assignments.filter(user__role=roles.MANAGER).exists(), store.name)

    def test_neighbor_stores_are_within_200_miles_of_region_c(self):
        region_c = list(Store.objects.filter(region__name="C"))
        for letter in seed_data.NEIGHBOR_STORES:
            stores = Store.objects.filter(region__name=letter)
            self.assertGreaterEqual(stores.count(), 5)
            for store in stores:
                nearest = min(
                    haversine_miles(store.latitude, store.longitude, c.latitude, c.longitude) for c in region_c
                )
                self.assertLessEqual(nearest, 200, store.name)

    def test_every_store_is_within_1000_miles_of_its_hub(self):
        for store in Store.objects.select_related("region__supply_hub"):
            hub = store.region.supply_hub
            self.assertLessEqual(haversine_miles(store.latitude, store.longitude, hub.latitude, hub.longitude), 1000)

    def test_seed_is_idempotent(self):
        before = (Store.objects.count(), User.objects.count())
        call_command("seed", verbosity=0, stdout=_Null())
        self.assertEqual(before, (Store.objects.count(), User.objects.count()))


class _Null:
    def write(self, *args, **kwargs):
        pass

    def flush(self):
        pass
