import io

from django.core.management import call_command
from django.test import TestCase

from catalog.models import Inventory, Shipment
from catalog.services import check_forecasted_shortages
from forecasting.models import SupplyForecast, SupplySchedule
from users.models import Store


class SupplySeedTests(TestCase):
    """The dev seed gives the supply and manager dashboards something to show."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0, stdout=io.StringIO())

    def test_supply_demo_data(self):
        logan = Store.objects.get(name="CodePop Logan Main")
        self.assertTrue(Inventory.objects.filter(supply_hub__isnull=False).exists())
        self.assertEqual(SupplyForecast.objects.filter(store=logan).values("ingredient").distinct().count(), 79)
        self.assertEqual(SupplySchedule.objects.count(), 4)
        self.assertEqual(
            sorted(Shipment.objects.filter(store=logan).values_list("status", flat=True)),
            ["canceled", "delivered", "in_transit", "planned"],
        )
        # Huckleberry is out and Strawberry sells fast. Other items depend on the day of the week the
        # seed runs (weekends are busier), so check only that these two are always reported.
        shortages = {s["name"] for s in check_forecasted_shortages(None, logan.id)["shortages"]}
        self.assertLessEqual({"Huckleberry", "Strawberry"}, shortages)

    def test_seeding_twice_adds_nothing(self):
        counts = (SupplyForecast.objects.count(), Shipment.objects.count(), Inventory.objects.count())
        call_command("seed", verbosity=0, stdout=io.StringIO())
        self.assertEqual((SupplyForecast.objects.count(), Shipment.objects.count(), Inventory.objects.count()), counts)
