"""ReportUserLocation: starting a `geolocation` order when the customer is near the store."""

from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_user, make_world
from orders import services
from orders.models import Order, Payment, Refund
from orders.services import TooManyRequests, report_user_location
from orders.tests.factories import make_cooler, make_in_progress_order, make_paid_order, make_working_machine
from users import roles
from users.models import StaffAssignment

# The test store is at 41.737, -111.834. 0.001 degrees of latitude is about 122 yards.
NEAR = (41.739, -111.834)  # about 240 yards
FAR = (41.75, -111.834)  # about 1,560 yards


class ReportUserLocationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.world = make_world()
        self.store = self.world.store
        make_cooler(self.store)
        make_working_machine(self.store)
        self.alice = make_user(self.store, "alice", location_opt_in=True)
        self.order = make_paid_order(self.store, self.world.drinks["dirty_coke"])
        Order.objects.filter(id=self.order.id).update(start_method="geolocation", user=self.alice)

    def report(self, where=NEAR, caller=None, **kw):
        return report_user_location(caller or self.alice, self.order.id, *where, **kw)

    def assertRefused(self, exc, code, **kw):  # noqa: N802
        with self.assertRaises(exc) as ctx:
            self.report(**kw)
        self.assertEqual(ctx.exception.code, code)

    def test_starts_the_order_within_500_yards(self):
        result = self.report()
        self.assertEqual((result["started"], result["reason"], result["status"]), (True, None, "in_progress"))
        self.assertLess(result["distanceMiles"], 500 / 1760)

    def test_too_far_away_does_not_start(self):
        result = self.report(FAR)
        self.assertEqual(
            (result["started"], result["reason"], result["status"]), (False, "too_far", "waiting_to_start")
        )
        self.assertGreater(result["distanceMiles"], 0.8)

    def test_unpaid_order_does_not_start(self):
        Payment.objects.filter(order=self.order).update(payment_status=Payment.FAILED)
        self.assertEqual(self.report()["reason"], "order_not_paid")

    def test_refund_under_review_does_not_start(self):
        Refund(payment=Payment.objects.get(order=self.order), amount="1.00", status=Refund.REQUESTED).save()
        self.assertEqual(self.report()["reason"], "refund_pending")

    def test_store_problem_is_reported_not_raised(self):
        make_in_progress_order(self.store)  # takes the only free cooler
        result = self.report()
        self.assertEqual((result["started"], result["reason"]), (False, "no_free_cooler"))

    def test_location_is_never_logged(self):
        with self.assertNoLogs("codepop", "DEBUG"):
            self.report(FAR)

    def test_one_report_every_15_seconds(self):
        self.report(FAR)
        self.assertRefused(TooManyRequests, "too_many_requests")
        cache.clear()  # what the cache timeout does after 15 seconds
        self.assertTrue(self.report()["started"])

    def test_location_must_be_valid(self):
        self.assertRefused(InvalidInput, "location_invalid", where=(91, 0))
        self.assertRefused(InvalidInput, "location_invalid", where=("north", 0))

    def test_only_geolocation_orders(self):
        Order.objects.filter(id=self.order.id).update(start_method="start_button")
        self.assertRefused(Conflict, "not_geolocation_order")

    def test_only_orders_waiting_to_start(self):
        self.report()
        cache.clear()
        self.assertRefused(Conflict, "order_not_waiting")

    def test_location_turned_off_in_settings(self):
        self.alice.location_opt_in = False
        self.alice.save(update_fields=["location_opt_in"])
        self.assertRefused(Conflict, "location_off")

    def test_guest_needs_the_right_pickup_code(self):
        Order.objects.filter(id=self.order.id).update(user=None)
        with self.assertRaises(NotFound):
            report_user_location(None, self.order.id, *NEAR, pickup_code="WRONG1")
        result = report_user_location(None, self.order.id, *NEAR, pickup_code=self.order.pickup_code)
        self.assertTrue(result["started"])

    def test_strangers_and_staff_are_refused(self):
        with self.assertRaises(NotFound):
            self.report(caller=make_user(self.store, "bob", location_opt_in=True))
        boss = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=boss, store=self.store).save()
        with self.assertRaises(NotPermitted):
            self.report(caller=boss)


class ReportUserLocationApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.world = make_world()
        make_cooler(self.world.store)
        make_working_machine(self.world.store)
        self.order = make_paid_order(self.world.store, self.world.drinks["dirty_coke"])
        Order.objects.filter(id=self.order.id).update(start_method="geolocation")
        self.url = f"/api/v1/orders/{self.order.id}/location/"

    def post(self, **body):
        return APIClient().post(self.url, {"pickupCode": self.order.pickup_code, **body}, format="json")

    def test_guest_reports_location_and_the_order_starts(self):
        res = self.post(latitude=NEAR[0], longitude=NEAR[1])
        self.assertEqual((res.status_code, res.data["started"]), (200, True), res.data)

    def test_second_report_within_15_seconds_is_429(self):
        self.post(latitude=FAR[0], longitude=FAR[1])
        res = self.post(latitude=FAR[0], longitude=FAR[1])
        self.assertEqual((res.status_code, res.data["error"]["code"]), (429, "too_many_requests"))

    def test_invalid_location_is_400(self):
        res = self.post(latitude=200, longitude=0)
        self.assertEqual(res.status_code, 400)

    def test_location_is_not_stored_on_the_order(self):
        with mock.patch.object(services, "haversine_miles", wraps=services.haversine_miles) as distance:
            self.post(latitude=NEAR[0], longitude=NEAR[1])
        distance.assert_called_once()
        self.order.refresh_from_db()
        self.assertNotIn(str(NEAR[0]), str(Order.objects.filter(id=self.order.id).values().first()))
