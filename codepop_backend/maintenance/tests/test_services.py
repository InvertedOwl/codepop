from uuid import uuid4

from django.test import TestCase

from maintenance.services import store_can_fill_orders


class StoreCanFillOrdersContractTests(TestCase):
    def test_every_store_can_fill_orders_until_machines_exist(self):
        self.assertTrue(store_can_fill_orders(uuid4()))
