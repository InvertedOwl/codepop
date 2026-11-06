from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from catalog.models import Drink, Inventory
from catalog.services import record_inventory_change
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
