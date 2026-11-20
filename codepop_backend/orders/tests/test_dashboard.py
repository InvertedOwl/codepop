"""GetStoreOrders and GetOrderStats: the manager dashboard's Orders and Revenue panels."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from common.errors import InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user, make_world
from orders import services
from orders.models import Order, OrderItem, Payment, PickupCooler, Refund
from orders.services import STORE_SYSTEM, update_order
from orders.tests.factories import make_cooler, make_in_progress_order, make_scheduled_order
from users import roles
from users.models import StaffAssignment

# 2026-11-18 13:00 in Denver (the test stores' time zone, UTC-7).
NOW = datetime(2026, 11, 18, 20, 0, tzinfo=UTC)


def staff(store, username, role=roles.MANAGER):
    user = make_user(store, username, role=role)
    if role in roles.STORE_SCOPED_ROLES:
        StaffAssignment(user=user, store=store).save()
    return user


def finished(store, started, *, make=5, wait=10, status="picked_up", code="DONE01", **kw):
    """A finished order started at `started`, ready `make` minutes later, picked up `wait` minutes after that."""
    ready = started + timedelta(minutes=make)
    fields = dict(
        store=store,
        status=status,
        start_method="start_button",
        pickup_code=code,
        total_price=Decimal("5.00"),
        created_at=started,
        started_at=started,
        ready_at=ready,
        picked_up_at=ready + timedelta(minutes=wait) if status == "picked_up" else None,
    )
    fields.update(kw)
    order = Order(**fields)
    order.save()
    return order


class GetStoreOrdersTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.drink = self.world.drinks["dirty_coke"]
        self.boss = staff(self.store, "boss")

    def orders(self, caller=None, **kw):
        return services.get_store_orders(caller or self.boss, self.store.id, **kw)

    def assertRefused(self, exc, code=None, caller=None, **kw):  # noqa: N802
        with self.assertRaises(exc) as ctx:
            self.orders(caller=caller, **kw)
        if code:
            self.assertEqual(ctx.exception.code, code)

    def test_queue_shows_active_orders_most_urgent_first(self):
        now = timezone.now()
        later = make_scheduled_order(self.store, self.drink, now + timedelta(hours=3), pickup_code="LATE01")
        soon = make_scheduled_order(self.store, self.drink, now + timedelta(hours=1), pickup_code="SOON01")
        started = make_in_progress_order(self.store)  # no ready time: sorted by when it was placed (now)
        finished(self.store, now - timedelta(hours=2))  # history, not the queue
        ids = [o["id"] for o in self.orders()["orders"]]
        self.assertEqual(ids, [started.id, soon.id, later.id])

    def test_history_is_newest_first_and_pages_with_before(self):
        old = finished(self.store, NOW - timedelta(days=2), code="OLD001")
        new = finished(self.store, NOW - timedelta(days=1), status="thrown_out", code="NEW001")
        history = self.orders(statuses=["picked_up", "thrown_out"])["orders"]
        self.assertEqual([o["id"] for o in history], [new.id, old.id])
        page = self.orders(statuses=["picked_up", "thrown_out"], before=new.created_at)["orders"]
        self.assertEqual([o["id"] for o in page], [old.id])
        self.assertEqual(len(self.orders(statuses=["picked_up", "thrown_out"], limit=1)["orders"]), 1)

    def test_date_range_uses_the_stores_local_days(self):
        late = finished(self.store, datetime(2026, 11, 17, 6, 30, tzinfo=UTC), code="LATE01")  # 23:30 on the 16th
        finished(self.store, datetime(2026, 11, 17, 18, tzinfo=UTC), code="NOON01")
        result = self.orders(statuses=["picked_up"], start_date=date(2026, 11, 16), end_date=date(2026, 11, 16))
        self.assertEqual([o["id"] for o in result["orders"]], [late.id])

    def test_each_order_has_items_payment_hold_and_username_but_no_pickup_code(self):
        alice = make_user(self.store, "alice")
        order = make_scheduled_order(self.store, self.drink, NOW + timedelta(hours=1), user=alice)
        Refund(payment=Payment.objects.get(order=order), amount="1.00", status=Refund.REQUESTED).save()
        row = self.orders()["orders"][0]
        self.assertEqual(row["items"], [{"drinkName": "Dirty Coke", "quantity": 1}])
        self.assertEqual((row["payment"]["isPaidInFull"], row["isOnHold"], row["username"]), (True, True, "alice"))
        self.assertNotIn("pickupCode", row)
        self.assertNotIn("email", row)

    def test_coolers_show_status_and_waiting_time(self):
        make_cooler(self.store, 1)
        busy = make_cooler(self.store, 2)
        make_cooler(self.store, 3, is_active=False)
        order = make_in_progress_order(self.store)
        update_order(STORE_SYSTEM, order.id, status="ready", cooler_id=busy.id)
        PickupCooler.objects.filter(id=busy.id).update(occupied_since=NOW - timedelta(minutes=42))
        coolers = self.orders(now=NOW)["coolers"]
        self.assertEqual([(c["coolerNumber"], c["status"]) for c in coolers], [(1, "empty"), (2, "in_use")])
        self.assertEqual((coolers[1]["currentOrderId"], coolers[1]["waitingMinutes"]), (order.id, 42))
        self.assertEqual(self.orders()["orders"][0]["coolerNumber"], 2)

    def test_errors(self):
        self.assertRefused(InvalidInput, "status_invalid", statuses=["done"])
        self.assertRefused(InvalidInput, "limit_invalid", limit=0)
        self.assertRefused(InvalidInput, "limit_invalid", limit=201)
        self.assertRefused(InvalidInput, "date_range_invalid", start_date=date(2026, 11, 1))
        self.assertRefused(InvalidInput, "date_range_invalid", start_date=date(2026, 11, 2), end_date=date(2026, 11, 1))
        with self.assertRaises(NotFound):
            services.get_store_orders(self.boss, make_store("Logan North", self.store.region).id)

    def test_who_can_see_the_queue(self):
        for role in (roles.REPAIR_STAFF, roles.ACCOUNT_USER):
            self.assertRefused(NotPermitted, caller=staff(self.store, role, role=role))
        self.orders(caller=staff(self.store, "adm", role=roles.ADMIN))
        self.orders(caller=staff(self.store, "root", role=roles.SUPER_ADMIN))
        self.orders(caller=STORE_SYSTEM)


class GetOrderStatsTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.boss = staff(self.store, "boss")
        monday = datetime(2026, 11, 16, 16, tzinfo=UTC)  # 9:00 Monday in Denver
        for i, make in enumerate([2, 4, 6, 8, 10]):
            finished(self.store, monday + timedelta(minutes=i), make=make, wait=make * 2, code=f"PU{i:04d}")
        original = Order.objects.order_by("created_at").first()
        finished(self.store, monday, status="thrown_out", code="THROWN")
        finished(self.store, monday + timedelta(days=7), make=3, code="REMAKE", total_price=0, original_order=original)
        # Scheduled: one ready on time, one late.
        finished(
            self.store,
            monday,
            code="ONTIME",
            start_method="scheduled_time",
            scheduled_ready_time=monday + timedelta(minutes=10),
        )
        finished(
            self.store,
            monday,
            code="LATE",
            start_method="scheduled_time",
            scheduled_ready_time=monday + timedelta(minutes=1),
        )

    def stats(self, caller=None, **kw):
        kw.setdefault("store_id", self.store.id)
        return services.get_order_stats(caller or self.boss, date(2026, 11, 16), date(2026, 11, 29), **kw)

    def test_counts_rates_and_times(self):
        total = self.stats()["total"]
        self.assertEqual(total["orderCount"], 9)
        self.assertEqual((total["countsByStatus"]["picked_up"], total["thrownOutCount"]), (8, 1))
        self.assertEqual((total["remakeCount"], total["remakeRate"]), (1, round(1 / 8, 3)))
        self.assertEqual(total["onTimeRate"], 0.5)
        make = total["makeTime"]  # 2, 4, 6, 8, 10, 5, 3, 5, 5 minutes
        self.assertEqual((make["medianMinutes"], make["p90Minutes"], make["count"]), (5, 10, 9))

    def test_groups_by_store_local_day_and_week(self):
        days = self.stats()["periods"]
        self.assertEqual([p["startDate"] for p in days], [date(2026, 11, 16), date(2026, 11, 23)])
        weeks = self.stats(group_by="week")["periods"]
        self.assertEqual([p["orderCount"] for p in weeks], [8, 1])

    def test_busiest_hours_in_store_local_time(self):
        hours = {h["hour"]: h["orderCount"] for h in self.stats()["ordersByHour"]}
        self.assertEqual(hours[9], 9)
        self.assertEqual(sum(hours.values()), 9)

    def test_no_orders_gives_empty_times(self):
        stats = services.get_order_stats(self.boss, date(2026, 1, 1), date(2026, 1, 31), store_id=self.store.id)
        self.assertEqual((stats["total"]["orderCount"], stats["total"]["makeTime"], stats["periods"]), (0, None, []))

    def test_super_admin_without_a_store_sees_every_store(self):
        north = make_store("Logan North", self.store.region)
        finished(north, datetime(2026, 11, 17, 16, tzinfo=UTC), code="NORTH1")
        root = staff(self.store, "root", role=roles.SUPER_ADMIN)
        self.assertEqual(self.stats(caller=root, store_id=None)["total"]["orderCount"], 10)
        self.assertEqual(self.stats(store_id=None)["total"]["orderCount"], 9)  # the manager's own store

    def test_errors(self):
        with self.assertRaises(InvalidInput):
            self.stats(group_by="hour")
        with self.assertRaises(InvalidInput):
            services.get_order_stats(self.boss, date(2025, 1, 1), date(2026, 11, 18), store_id=self.store.id)
        with self.assertRaises(NotPermitted):
            self.stats(caller=staff(self.store, "fix", role=roles.REPAIR_STAFF))


class DashboardApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.client = APIClient()
        self.client.force_authenticate(staff(self.store, "boss"))
        finished(self.store, NOW - timedelta(days=1), status="thrown_out")
        OrderItem(
            order=Order.objects.get(), drink=self.world.drinks["dirty_coke"], quantity=2, unit_price="3.50"
        ).save()

    def test_store_orders_with_comma_separated_statuses(self):
        res = self.client.get(f"/api/v1/stores/{self.store.id}/orders/", {"statuses": "picked_up,thrown_out"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([o["status"] for o in res.json()["orders"]], ["thrown_out"])
        self.assertEqual(res.json()["orders"][0]["totalPrice"], "5.00")

    def test_order_stats(self):
        res = self.client.get(
            "/api/v1/order-stats/", {"startDate": "2026-11-01", "endDate": "2026-11-30", "groupBy": "week"}
        )
        self.assertEqual((res.status_code, res.json()["total"]["thrownOutCount"]), (200, 1), res.data)

    def test_customers_and_guests_are_refused(self):
        customer = APIClient()
        customer.force_authenticate(make_user(self.store, "alice"))
        self.assertEqual(customer.get(f"/api/v1/stores/{self.store.id}/orders/").status_code, 403)
        self.assertEqual(APIClient().get("/api/v1/order-stats/").status_code, 401)
