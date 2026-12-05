"""AuditLog entries written by the orders app (LLD UpdateOrder step 6, ConfirmCardPayment)."""

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from common.errors import Conflict
from common.models import AuditLog, FakePaymentIntent
from common.testing import make_user, make_world
from orders import services
from orders.models import Payment
from orders.tests.factories import make_working_machine
from users import roles
from users.models import StaffAssignment


@override_settings(PAYMENT_PROVIDER="fake")
class OrderAuditTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_working_machine(self.store)  # paying needs a store that can make drinks
        self.client = APIClient()
        body = {
            "storeId": str(self.store.id),
            "items": [{"drinkId": str(self.world.drinks["dirty_coke"].id), "quantity": 1}],
            "startMethod": "start_button",
        }
        self.order = self.client.post("/api/v1/orders/", body, format="json").data

    def test_staff_cancel_is_audited_against_the_order(self):
        manager = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.store).save()
        self.client.force_authenticate(manager)
        res = self.client.patch(f"/api/v1/orders/{self.order['id']}/", {"status": "canceled"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        entry = AuditLog.objects.get(action="cancel_order")
        self.assertEqual(
            (entry.user, entry.entity_type, entry.entity_id, entry.store),
            (manager, "orderTable", self.order["id"], self.store),
        )

    def test_payment_mismatch_is_kept_and_audited(self):
        start = self.client.post(
            f"/api/v1/orders/{self.order['id']}/payments/", {"pickupCode": self.order["pickupCode"]}, format="json"
        )
        processor_id = start.data["payment"]["processorPaymentId"]
        FakePaymentIntent.objects.filter(id=processor_id).update(amount_cents=1)  # charged less than the order

        with self.assertRaises(Conflict) as ctx:
            services.confirm_card_payment(processor_id)
        self.assertEqual(ctx.exception.code, "payment_mismatch")
        # The error no longer rolls these back.
        payment = Payment.objects.get(processor_payment_id=processor_id)
        self.assertEqual(payment.payment_status, Payment.FAILED)
        entry = AuditLog.objects.get(action="payment_mismatch")
        self.assertEqual((entry.entity_type, entry.entity_id, entry.store), ("payment", payment.id, self.store))
