from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from catalog.models import Drink, Inventory, Shipment, ShipmentItem
from catalog.services import record_inventory_change
from catalog.tests.factories import make_hub
from common.testing import make_user, make_world


class CatalogConstraintTests(TestCase):
    def setUp(self):
        self.world = make_world()

    def test_menu_drinks_have_no_creator(self):
        user = make_user(self.world.store)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Drink(name="x", source="menu", size="small", ice_level="none", base_price=1, created_by=user).save()

    def test_inventory_quantity_is_the_sum_of_usage(self):
        inv = Inventory.objects.get(store=self.world.store, ingredient=self.world.ingredients["coke"])
        self.assertEqual(inv.quantity, Decimal("100"))
        record_inventory_change(inv, Decimal("-30"), "waste")
        inv.refresh_from_db()
        self.assertEqual(inv.quantity, Decimal("70"))

    def test_usage_sign_must_match_reason(self):
        inv = Inventory.objects.get(store=self.world.store, ingredient=self.world.ingredients["coke"])
        with self.assertRaises(IntegrityError), transaction.atomic():
            record_inventory_change(inv, Decimal("5"), "waste")
        with self.assertRaises(IntegrityError), transaction.atomic():
            record_inventory_change(inv, Decimal("5"), "order")  # order reason needs an order


class ShipmentConstraintTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.hub = make_hub(self.world.region)

    def shipment(self, **fields):
        values = {"store": self.world.store, "supply_hub": self.hub, "scheduled_date": date(2026, 12, 1)}
        values.update(fields)
        return Shipment(**values)

    def test_comes_from_a_hub_or_a_local_supplier_but_not_both(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.shipment(local_supplier_name="Bob's Syrups").save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.shipment(supply_hub=None).save()
        self.shipment(supply_hub=None, local_supplier_name="Bob's Syrups").save()

    def test_delivered_at_is_set_only_when_delivered(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.shipment(status="delivered").save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.shipment(delivered_at=timezone.now()).save()
        self.shipment(status="delivered", delivered_at=timezone.now()).save()

    def test_status_must_be_an_lld_value(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.shipment(status="lost").save()

    def test_items_are_unique_per_ingredient_and_positive(self):
        shipment = self.shipment()
        shipment.save()
        coke = self.world.ingredients["coke"]
        ShipmentItem(shipment=shipment, ingredient=coke, quantity=5).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ShipmentItem(shipment=shipment, ingredient=coke, quantity=5).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ShipmentItem(shipment=shipment, ingredient=self.world.ingredients["sprite"], quantity=0).save()

    def test_shipment_usage_needs_a_shipment(self):
        inv = Inventory.objects.get(store=self.world.store, ingredient=self.world.ingredients["coke"])
        with self.assertRaises(IntegrityError), transaction.atomic():
            record_inventory_change(inv, Decimal("5"), "shipment_in")
        shipment = self.shipment()
        shipment.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            record_inventory_change(inv, Decimal("5"), "restock", shipment_id=shipment.id)
