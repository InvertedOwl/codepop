"""StartCardPayment hands a payer's unfinished card payment back to finish instead of starting another."""

from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from common.models import AuditLog, FakePaymentIntent
from common.providers.payments import FakePaymentProvider
from common.testing import make_user, make_world
from orders import services
from orders.models import Payment
from orders.tests.factories import make_working_machine
from users import roles
from users.models import StaffAssignment


@override_settings(STORE_TAX_RATE=0.10, PAYMENT_PROVIDER="fake")
class ResumePaymentTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_working_machine(self.store)  # paying needs a store that can make drinks
        self.alice = make_user(self.store, "alice")
        self.client = APIClient()
        self.client.force_authenticate(self.alice)
        self.addCleanup(setattr, FakePaymentProvider, "outage", False)

    def create(self, client=None):
        body = {
            "storeId": str(self.store.id),
            "items": [{"drinkId": str(self.world.drinks["dirty_coke"].id), "quantity": 2}],
            "startMethod": "start_button",
        }
        res = (client or self.client).post("/api/v1/orders/", body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def start(self, order, client=None, **extra):
        return (client or self.client).post(f"/api/v1/orders/{order['id']}/payments/", extra, format="json")

    def info(self, order, client=None, **query):
        return (client or self.client).get(f"/api/v1/orders/{order['id']}/", query).data

    def intent(self, res):
        return FakePaymentIntent.objects.get(id=res.data["payment"]["processorPaymentId"])

    def test_closed_checkout_is_resumed_with_the_same_intent(self):
        order = self.create()
        first = self.start(order)
        self.assertEqual((first.status_code, first.data["resumed"]), (201, False))
        again = self.start(order)
        self.assertEqual((again.status_code, again.data["resumed"]), (200, True))
        self.assertEqual(again.data["payment"]["id"], first.data["payment"]["id"])
        self.assertEqual(again.data["clientSecret"], first.data["clientSecret"])
        self.assertEqual(Payment.objects.count(), 1)

    def test_queued_payment_started_by_the_job_can_be_finished(self):
        order = self.create()
        FakePaymentProvider.outage = True
        self.assertEqual(self.start(order).data["payment"]["paymentStatus"], "queued")
        FakePaymentProvider.outage = False
        services.process_queued_payments(self.store.id)
        self.assertTrue(self.info(order)["payment"]["canResume"])

        res = self.start(order)
        self.assertTrue(res.data["resumed"])
        self.assertTrue(res.data["clientSecret"])
        self.client.post(
            f"/api/v1/dev/fake-payments/{res.data['payment']['processorPaymentId']}/", {"outcome": "succeed"}
        )
        self.assertTrue(self.info(order)["payment"]["isPaidInFull"])

    def test_payment_already_made_is_confirmed_not_charged_again(self):
        order = self.create()
        first = self.start(order)
        FakePaymentProvider.simulate_customer_action(first.data["payment"]["processorPaymentId"], "succeed")
        res = self.start(order)  # the webhook and the app's confirm never arrived
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["resumed"])
        self.assertEqual(res.data["payment"]["paymentStatus"], "successful")
        self.assertIsNone(res.data["clientSecret"])
        self.assertEqual(Payment.objects.count(), 1)
        self.assertFalse(self.info(order)["payment"]["canResume"])

    def test_processing_payment_is_returned_without_a_checkout(self):
        order = self.create()
        first = self.start(order)
        FakePaymentProvider.simulate_customer_action(first.data["payment"]["processorPaymentId"], "processing")
        res = self.start(order)
        self.assertEqual(res.data["payment"]["paymentStatus"], "pending")
        self.assertIsNone(res.data["clientSecret"])
        self.assertEqual(Payment.objects.count(), 1)

    def test_canceled_intent_is_marked_failed_and_a_new_payment_starts(self):
        order = self.create()
        first = self.start(order)
        FakePaymentIntent.objects.filter(id=self.intent(first).id).update(status="canceled")
        res = self.start(order)
        self.assertEqual((res.status_code, res.data["resumed"]), (201, False))
        self.assertNotEqual(res.data["payment"]["id"], first.data["payment"]["id"])
        self.assertEqual(Payment.objects.get(id=first.data["payment"]["id"]).payment_status, Payment.FAILED)

    def test_mismatched_intent_is_failed_and_audited_then_a_new_payment_starts(self):
        order = self.create()
        first = self.start(order)
        FakePaymentIntent.objects.filter(id=self.intent(first).id).update(status="succeeded", amount_cents=1)
        res = self.start(order)
        self.assertEqual(res.status_code, 201)
        old = Payment.objects.get(id=first.data["payment"]["id"])
        self.assertEqual(old.payment_status, Payment.FAILED)
        self.assertTrue(AuditLog.objects.filter(action="payment_mismatch", entity_id=old.id).exists())

    def test_a_different_amount_is_refused_while_a_payment_is_unfinished(self):
        order = self.create()
        self.start(order)
        res = self.start(order, amount="1.00")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.data["error"]["code"], "payment_in_progress")

    def test_the_same_amount_resumes(self):
        order = self.create()
        first = self.start(order, amount="1.00")
        res = self.start(order, amount="1.00")
        self.assertEqual(res.data["payment"]["id"], first.data["payment"]["id"])

    def test_processor_unreachable_leaves_the_payment_alone(self):
        order = self.create()
        first = self.start(order)
        FakePaymentProvider.outage = True
        res = self.start(order)
        self.assertEqual(res.status_code, 503)
        self.assertEqual(Payment.objects.get(id=first.data["payment"]["id"]).payment_status, Payment.PENDING)

    def test_guest_resumes_with_the_pickup_code(self):
        guest = APIClient()
        order = self.create(client=guest)
        code = order["pickupCode"]
        first = self.start(order, client=guest, pickupCode=code)
        self.assertTrue(self.info(order, client=guest, pickupCode=code)["payment"]["canResume"])
        res = self.start(order, client=guest, pickupCode=code)
        self.assertEqual(res.data["payment"]["id"], first.data["payment"]["id"])

    def test_another_payer_does_not_get_the_owners_payment(self):
        order = self.create()
        self.start(order)
        bob = APIClient()
        bob.force_authenticate(make_user(self.store, "bob"))
        res = self.start(order, client=bob, pickupCode=order["pickupCode"])
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.data["error"]["code"], "nothing_owed")

    def test_can_resume_is_false_without_an_unfinished_payment(self):
        order = self.create()
        self.assertFalse(self.info(order)["payment"]["canResume"])
        first = self.start(order)
        self.client.post(
            f"/api/v1/dev/fake-payments/{first.data['payment']['processorPaymentId']}/", {"outcome": "decline"}
        )
        self.assertFalse(self.info(order)["payment"]["canResume"])

    def queued(self, order):
        FakePaymentProvider.outage = True
        res = self.start(order)
        FakePaymentProvider.outage = False
        self.assertEqual(res.data["payment"]["paymentStatus"], "queued")
        return res

    def test_queued_payment_starts_when_the_customer_presses_pay(self):
        order = self.create()
        first = self.queued(order)
        self.assertTrue(self.info(order)["payment"]["canResume"])  # "Finish paying" shows without the job
        res = self.start(order)
        self.assertEqual((res.status_code, res.data["resumed"]), (200, True))
        self.assertEqual(res.data["payment"]["id"], first.data["payment"]["id"])
        self.assertEqual(res.data["payment"]["paymentStatus"], "pending")
        self.assertTrue(res.data["clientSecret"])
        self.assertEqual(Payment.objects.count(), 1)

    def test_queued_payment_stays_queued_while_the_processor_is_still_down(self):
        order = self.create()
        first = self.queued(order)
        FakePaymentProvider.outage = True
        res = self.start(order)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["payment"]["paymentStatus"], "queued")
        self.assertIsNone(res.data["clientSecret"])
        self.assertEqual(Payment.objects.get(id=first.data["payment"]["id"]).payment_status, Payment.QUEUED)

    def test_manager_sees_a_payment_in_progress_not_money_owed(self):
        manager = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.store).save()
        staff = APIClient()
        staff.force_authenticate(manager)
        order = self.create()
        self.start(order)  # the customer closed the checkout
        rows = staff.get(f"/api/v1/stores/{self.store.id}/orders/").data["orders"]
        payment = next(r for r in rows if str(r["id"]) == str(order["id"]))["payment"]
        self.assertFalse(payment["isPaidInFull"])
        self.assertEqual(payment["amountOwed"], Decimal("0.00"))
        self.assertEqual(payment["amountInProgress"], Decimal(order["totalPrice"]))

    def test_test_checkout_can_finish_a_payment_left_processing(self):
        """The app sends a pending fake payment back to the test checkout; succeeding there must still work."""
        order = self.create()
        first = self.start(order)
        processor_id = first.data["payment"]["processorPaymentId"]
        self.client.post(f"/api/v1/dev/fake-payments/{processor_id}/", {"outcome": "processing"})
        res = self.start(order)
        self.assertEqual((res.data["provider"], res.data["payment"]["paymentStatus"]), ("fake", "pending"))
        self.client.post(f"/api/v1/dev/fake-payments/{processor_id}/", {"outcome": "succeed"})
        self.assertTrue(self.info(order)["payment"]["isPaidInFull"])
