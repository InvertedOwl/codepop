from datetime import timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from catalog.models import Inventory
from common.models import SyncOutbox, SyncTombstone
from common.providers.payments import FakePaymentProvider
from common.testing import make_store, make_user, make_world
from orders import services
from orders.models import Order, OrderItem, Payment, Refund
from orders.tests.factories import make_cooler, make_working_machine


@override_settings(STORE_TAX_RATE=0.10, PAYMENT_PROVIDER="fake")
class OrderFlowTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_cooler(self.store)
        make_working_machine(self.store)
        self.client = APIClient()
        self.drink = self.world.drinks["dirty_coke"]  # $3.50

    def create(self, client=None, **overrides):
        body = {
            "storeId": str(self.store.id),
            "items": [{"drinkId": str(self.drink.id), "quantity": 2}],
            "startMethod": "start_button",
        }
        body.update(overrides)
        return (client or self.client).post("/api/v1/orders/", body, format="json")

    def pay(self, order, outcome="succeed", client=None, **extra):
        client = client or self.client
        start = client.post(f"/api/v1/orders/{order['id']}/payments/", extra, format="json")
        self.assertEqual(start.status_code, 201, start.data)
        processor_id = start.data["payment"]["processorPaymentId"]
        return client.post(f"/api/v1/dev/fake-payments/{processor_id}/", {"outcome": outcome})

    def test_guest_order_is_priced_on_the_server(self):
        res = self.create()
        self.assertEqual(res.status_code, 201, res.data)
        body = res.json()  # money is sent as strings
        self.assertEqual((body["subtotal"], body["taxAmount"], body["totalPrice"]), ("7.00", "0.70", "7.70"))
        self.assertEqual(res.data["status"], "waiting_to_start")
        self.assertEqual(len(res.data["pickupCode"]), 6)

    def test_order_cannot_start_until_paid_then_uses_stock(self):
        order = self.create().data
        code = order["pickupCode"]
        start = self.client.patch(f"/api/v1/orders/{order['id']}/", {"status": "in_progress", "pickupCode": code})
        self.assertEqual(start.data["error"]["code"], "order_not_paid")

        paid = self.pay(order, pickupCode=code)
        self.assertTrue(paid.data["isPaidInFull"], paid.data)

        start = self.client.patch(f"/api/v1/orders/{order['id']}/", {"status": "in_progress", "pickupCode": code})
        self.assertEqual(start.data["status"], "in_progress", start.data)
        coke = Inventory.objects.get(store=self.store, ingredient=self.world.ingredients["coke"])
        self.assertEqual(coke.quantity, Decimal("76"))  # 100 - 2 drinks x 12 oz

    def test_declined_payment_leaves_order_unpaid(self):
        order = self.create().data
        res = self.pay(order, outcome="decline", pickupCode=order["pickupCode"])
        self.assertEqual(res.data["payment"]["paymentStatus"], "failed")
        self.assertFalse(res.data["isPaidInFull"])

    def test_cancel_refunds_successful_payments(self):
        order = self.create().data
        self.pay(order, pickupCode=order["pickupCode"])
        res = self.client.patch(
            f"/api/v1/orders/{order['id']}/", {"status": "canceled", "pickupCode": order["pickupCode"]}
        )
        self.assertEqual(res.data["status"], "canceled")
        self.assertEqual(res.json()["payment"]["amountRefunded"], "7.70")
        self.assertEqual(Refund.objects.get().status, Refund.COMPLETED)

    def test_payment_that_succeeds_after_cancel_is_refunded(self):
        order = self.create().data
        start = self.client.post(f"/api/v1/orders/{order['id']}/payments/", {"pickupCode": order["pickupCode"]})
        Order.objects.filter(id=order["id"]).update(status="canceled")
        self.client.post(
            f"/api/v1/dev/fake-payments/{start.data['payment']['processorPaymentId']}/", {"outcome": "succeed"}
        )
        self.assertEqual(Refund.objects.get().status, Refund.COMPLETED)

    def test_started_orders_cannot_be_canceled(self):
        order = self.create().data
        self.pay(order, pickupCode=order["pickupCode"])
        self.client.patch(
            f"/api/v1/orders/{order['id']}/", {"status": "in_progress", "pickupCode": order["pickupCode"]}
        )
        res = self.client.patch(
            f"/api/v1/orders/{order['id']}/", {"status": "canceled", "pickupCode": order["pickupCode"]}
        )
        self.assertEqual(res.data["error"]["code"], "status_change_not_allowed")

    def test_confirm_is_idempotent_and_amount_comes_from_the_order(self):
        order = self.create().data
        start = self.client.post(
            f"/api/v1/orders/{order['id']}/payments/", {"pickupCode": order["pickupCode"], "amount": "100.00"}
        )
        self.assertEqual(start.data["error"]["code"], "amount_invalid")
        start = self.client.post(f"/api/v1/orders/{order['id']}/payments/", {"pickupCode": order["pickupCode"]})
        pid = start.data["payment"]["processorPaymentId"]
        FakePaymentProvider.simulate_customer_action(pid, "succeed")
        for _ in range(2):
            res = self.client.post("/api/v1/payments/confirm/", {"processorPaymentId": pid})
        self.assertEqual(res.data["payment"]["paymentStatus"], "successful")
        self.assertEqual(Payment.objects.count(), 1)

    def test_payment_provider_outage_queues_the_payment(self):
        order = self.create().data
        FakePaymentProvider.outage = True
        try:
            res = self.client.post(f"/api/v1/orders/{order['id']}/payments/", {"pickupCode": order["pickupCode"]})
        finally:
            FakePaymentProvider.outage = False
        self.assertEqual(res.data["payment"]["paymentStatus"], "queued")
        self.assertIsNone(res.data["clientSecret"])

    def test_split_payment(self):
        order = self.create().data
        self.pay(order, pickupCode=order["pickupCode"], amount="5.00")
        info = self.client.get(f"/api/v1/orders/{order['id']}/", {"pickupCode": order["pickupCode"]}).json()
        self.assertEqual((info["payment"]["amountOwed"], info["payment"]["isPaidInFull"]), ("2.70", False))

    def test_orders_are_hidden_from_other_people(self):
        owner = make_user(self.store, "owner")
        owner_client = APIClient()
        owner_client.force_authenticate(owner)
        order = self.create(client=owner_client).data
        stranger = APIClient()
        stranger.force_authenticate(make_user(self.store, "stranger"))
        self.assertEqual(stranger.get(f"/api/v1/orders/{order['id']}/").status_code, 404)
        self.assertEqual(APIClient().get(f"/api/v1/orders/{order['id']}/").status_code, 404)
        self.assertEqual(APIClient().get(f"/api/v1/orders/{order['id']}/", {"pickupCode": "WRONG1"}).status_code, 404)
        self.assertEqual(owner_client.get(f"/api/v1/orders/{order['id']}/").status_code, 200)
        self.assertEqual(len(owner_client.get("/api/v1/me/orders/").data["orders"]), 1)

    def test_out_of_stock_drinks_are_rejected(self):
        inv = Inventory.objects.get(store=self.store, ingredient=self.world.ingredients["vanilla"])
        from catalog.services import record_inventory_change

        record_inventory_change(inv, Decimal("-99"), "waste")  # 1 pump left, 2 drinks need 4
        res = self.create()
        self.assertEqual((res.status_code, res.data["error"]["code"]), (409, "ingredient_out_of_stock"))

    def test_closed_store_rejects_start_button_but_accepts_scheduled(self):
        closed = make_store("Night Owl", hours=None)
        for ing in self.world.ingredients.values():
            from common.testing import stock

            stock(closed, ing)
        res = self.create(storeId=str(closed.id))
        self.assertEqual(res.data["error"]["code"], "store_closed")
        res = self.create(
            startMethod="scheduled_time", scheduledReadyTime=(timezone.now() + timedelta(hours=2)).isoformat()
        )
        self.assertEqual(res.data["status"], "scheduled", res.data)

    def test_empty_cart(self):
        res = self.create(items=[])
        self.assertEqual(res.status_code, 400)


class NearbyStoresTests(TestCase):
    def test_sorted_by_distance_when_location_given(self):
        make_world()
        make_store("Salt Lake", lat="40.760", lng="-111.891")
        res = APIClient().get("/api/v1/stores/", {"latitude": 40.7, "longitude": -111.9})
        names = [s["name"] for s in res.data["stores"]]
        self.assertEqual(names, ["Salt Lake", "Logan Main"])
        self.assertTrue(res.data["stores"][0]["isOpenNow"])
        self.assertEqual(len(res.data["stores"][0]["hours"]), 7)

    def test_half_a_location_is_invalid(self):
        res = APIClient().get("/api/v1/stores/", {"latitude": 40.7})
        self.assertEqual(res.data["error"]["code"], "location_invalid")


class RemoveItemsSyncTests(TestCase):
    """Removing drinks from an order deletes each OrderItem through sync, so peers delete it too."""

    def test_each_removed_item_gets_a_tombstone_and_outbox_row(self):
        world = make_world()
        alice = make_user(world.store, "alice")
        coke, sprite = world.drinks["dirty_coke"], world.drinks["cherry_sprite"]
        order = services.create_order(
            alice, store_id=world.store.id, items=[(coke.id, 1), (sprite.id, 1)], start_method="start_button"
        )
        removed = OrderItem.objects.get(order=order, drink=sprite)

        services.update_order(alice, order.id, remove_items=[sprite.id])

        self.assertEqual(list(OrderItem.objects.filter(order=order).values_list("drink", flat=True)), [coke.id])
        self.assertTrue(SyncTombstone.objects.filter(entity_type="orderItem", entity_id=removed.id).exists())
        self.assertTrue(
            SyncOutbox.objects.filter(entity_type="orderItem", entity_id=removed.id, operation="delete").exists()
        )
