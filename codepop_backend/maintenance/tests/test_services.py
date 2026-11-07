from django.test import SimpleTestCase

from maintenance.services import store_can_fill_orders


class StoreCanFillOrdersContractTests(SimpleTestCase):
    def test_every_store_can_fill_orders_until_machines_exist(self):
        self.assertTrue(store_can_fill_orders("any-store-id"))
