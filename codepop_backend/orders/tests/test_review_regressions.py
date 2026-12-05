"""Regression tests for issues found in the independent code review (see team-learning/review-2026-11-02.md)."""

from decimal import Decimal

from django.conf import settings
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from common.providers.payments import FakePaymentProvider
from common.testing import make_user, make_world
from orders import services
from orders.models import Order, OrderStatus, Payment, Refund
from orders.tests.factories import make_working_machine
from users import roles
from users.models import StaffAssignment


@override_settings(STORE_TAX_RATE=0.10, PAYMENT_PROVIDER="fake")
class ReviewRegressionTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_working_machine(self.store)  # paying needs a store that can make drinks
        self.alice = make_user(self.store, "alice")
        self.client = APIClient()
        self.client.force_authenticate(self.alice)

    def order(self, **kw):
        d = self.world.drinks
        items = kw.pop("items", [(d["dirty_coke"].id, 1), (d["cherry_sprite"].id, 1)])
        return services.create_order(self.alice, store_id=self.store.id, items=items, start_method="start_button", **kw)

    def staff(self, username, role):
        user = make_user(self.store, username, role=role)
        StaffAssignment(user=user, store=self.store).save()
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_items_locked_while_a_payment_is_pending(self):
        order = self.order()
        services.start_card_payment(self.alice, order.id)
        res = self.client.patch(
            f"/api/v1/orders/{order.id}/", {"removeItems": [str(self.world.drinks["cherry_sprite"].id)]}, format="json"
        )
        self.assertEqual(res.data["error"]["code"], "payment_in_progress")

    def test_cancel_completes_an_existing_requested_refund(self):
        order = self.order()
        started = services.start_card_payment(self.alice, order.id)
        services.simulate_fake_payment(started["payment"].processor_payment_id, "succeed")
        payment = Payment.objects.get()
        Refund(payment=payment, amount=payment.amount, status=Refund.REQUESTED).save()
        res = self.client.patch(f"/api/v1/orders/{order.id}/", {"status": "canceled"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(list(Refund.objects.values_list("status", flat=True)), [Refund.COMPLETED])

    def test_repair_staff_cannot_see_or_cancel_orders(self):
        order = self.order()
        repair = self.staff("fixit", roles.REPAIR_STAFF)
        self.assertEqual(repair.get(f"/api/v1/orders/{order.id}/").status_code, 404)
        self.assertEqual(repair.patch(f"/api/v1/orders/{order.id}/", {"status": "canceled"}).status_code, 404)
        manager = self.staff("boss", roles.MANAGER)
        self.assertEqual(manager.get(f"/api/v1/orders/{order.id}/").status_code, 200)

    def test_pickup_code_on_an_account_order_only_allows_paying(self):
        order = self.order()
        bob = APIClient()
        bob.force_authenticate(make_user(self.store, "bob"))
        code = {"pickupCode": order.pickup_code}
        self.assertEqual(bob.get(f"/api/v1/orders/{order.id}/", code).status_code, 404)
        self.assertEqual(bob.patch(f"/api/v1/orders/{order.id}/", {"status": "canceled", **code}).status_code, 404)
        split = bob.post(f"/api/v1/orders/{order.id}/payments/", {"amount": "1.00", **code})
        self.assertEqual(split.status_code, 201, split.data)
        self.assertEqual(Order.objects.get(id=order.id).status, OrderStatus.WAITING_TO_START)

    def test_remakes_belong_to_the_customer_and_cannot_grow(self):
        original = self.order()
        Order.objects.filter(id=original.id).update(status=OrderStatus.CANCELED)
        manager = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.store).save()
        args = dict(
            store_id=self.store.id, items=[(self.world.drinks["dirty_coke"].id, 1)], start_method="start_button"
        )
        from common.errors import Conflict

        with self.assertRaises(Conflict):  # only finished orders can be remade
            services.create_order(manager, original_order_id=original.id, **args)
        Order.objects.filter(id=original.id).update(
            status=OrderStatus.READY, started_at=original.created_at, ready_at=original.created_at
        )
        remake = services.create_order(manager, original_order_id=original.id, **args)
        self.assertEqual((remake.user_id, remake.total_price), (self.alice.id, Decimal("0.00")))
        with self.assertRaises(Conflict):
            services.update_order(self.alice, remake.id, add_items=[(self.world.drinks["cherry_sprite"].id, 5)])
        with self.assertRaises(Conflict):
            services.create_order(manager, original_order_id=original.id, **args)

    def test_adding_items_respects_the_order_limit(self):
        order = self.order(items=[(self.world.drinks["dirty_coke"].id, 3)])
        res = self.client.patch(
            f"/api/v1/orders/{order.id}/",
            {"addItems": [{"drinkId": str(self.world.drinks["dirty_coke"].id), "quantity": 18}]},
            format="json",
        )
        self.assertEqual(res.data["error"]["code"], "too_many_items")

    def test_pending_processor_refund_is_not_marked_completed(self):
        order = self.order()
        started = services.start_card_payment(self.alice, order.id)
        services.simulate_fake_payment(started["payment"].processor_payment_id, "succeed")
        from common.providers import payments as p

        original = FakePaymentProvider.create_refund
        FakePaymentProvider.create_refund = lambda self, **kw: p.RefundInfo(id="re_pending", status="pending")
        try:
            services.update_order(self.alice, order.id, status="canceled")
        finally:
            FakePaymentProvider.create_refund = original
        refund = Refund.objects.get()
        self.assertEqual((refund.status, refund.processor_refund_id), (Refund.APPROVED, "re_pending"))
        self.assertIsNone(refund.completed_at)
        self.assertEqual(settings.PAYMENT_PROVIDER, "fake")
