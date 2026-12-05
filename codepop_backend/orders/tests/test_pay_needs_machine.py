"""StartCardPayment asks the machine rule before any money moves (maintenance.services.store_can_fill_orders).

The rule is asked again when the order starts (LLD UpdateOrder). Asking here too means a customer can't pay for a
drink the store can't make.
"""

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from common.errors import Conflict
from common.testing import make_user, make_world
from maintenance.models import Machine
from maintenance.tests.factories import make_machine
from orders import services
from orders.models import Payment
from orders.tests.factories import make_cooler, make_working_machine


@override_settings(PAYMENT_PROVIDER="fake")
class PayNeedsAWorkingMachineTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_cooler(self.store)
        self.alice = make_user(self.store)
        self.order = services.create_order(
            self.alice,
            store_id=self.store.id,
            items=[(self.world.drinks["dirty_coke"].id, 1)],
            start_method="start_button",
        )

    def assertCannotPay(self):
        with self.assertRaises(Conflict) as ctx:
            services.start_card_payment(self.alice, self.order.id)
        self.assertEqual(ctx.exception.code, "no_machine_available")
        self.assertEqual(Payment.objects.count(), 0)  # nothing was charged or queued

    def test_a_store_with_no_machines(self):
        self.assertCannotPay()

    def test_a_store_whose_machines_are_all_down(self):
        make_machine(self.store, status=Machine.OUT_OF_ORDER)
        make_machine(self.store, machine_type="syrup_pump", is_shut_down=True)
        self.assertCannotPay()

    def test_one_working_machine_is_enough(self):
        make_machine(self.store, status=Machine.OUT_OF_ORDER)
        make_working_machine(self.store)
        payment = services.start_card_payment(self.alice, self.order.id)["payment"]
        self.assertEqual(payment.payment_status, Payment.PENDING)

    def test_the_api_answers_409_with_a_message_for_the_customer(self):
        client = APIClient()
        client.force_authenticate(self.alice)
        res = client.post(f"/api/v1/orders/{self.order.id}/payments/", {}, format="json")
        self.assertEqual(res.status_code, 409, res.data)
        self.assertEqual(res.data["error"]["code"], "no_machine_available")
        self.assertIn("machines", res.data["error"]["message"])
