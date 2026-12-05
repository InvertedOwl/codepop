from uuid import uuid4

from django.test import TestCase

from maintenance.services import store_can_fill_orders


class StoreCanFillOrdersContractTests(TestCase):
    def test_a_store_with_no_machines_cannot_fill_orders(self):
        self.assertFalse(store_can_fill_orders(uuid4()))
