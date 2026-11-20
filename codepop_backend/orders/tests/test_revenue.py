"""CalculateDailyRevenue, GetRevenueReport, AddStoreExpense, GetStoreExpenses (LLD Payment service)."""

from datetime import UTC, date, datetime, time
from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from common.errors import InvalidInput, NotFound, NotPermitted
from common.models import AuditLog
from common.testing import make_store, make_user, make_world
from orders import services
from orders.models import Order, Payment, Refund, Revenue, StoreExpense
from orders.services import STORE_SYSTEM
from users import roles
from users.models import StaffAssignment

# 2026-11-18 13:00 in Denver (the test stores' time zone, UTC-7).
NOW = datetime(2026, 11, 18, 20, 0, tzinfo=UTC)
TODAY = date(2026, 11, 18)
YESTERDAY = date(2026, 11, 17)


def paid_order(store, paid_at, *, total="11.00", tax="1.00", code="PAY001", method=Payment.CARD):
    """A picked-up order paid in full at `paid_at`. Its pre-tax share is (total - tax) / total."""
    order = Order(
        store=store,
        status="canceled",
        start_method="start_button",
        pickup_code=code,
        total_price=Decimal(total),
        tax_amount=Decimal(tax),
        created_at=paid_at,
    )
    order.save()
    payment = Payment(
        order=order,
        amount=Decimal(total),
        payment_method=method,
        payment_status=Payment.SUCCESSFUL,
        processor_payment_id=f"pi_{code}" if method == Payment.CARD else None,
        created_at=paid_at,
    )
    payment.save()
    return payment


def refund(payment, amount, completed_at):
    Refund(payment=payment, amount=Decimal(amount), status=Refund.COMPLETED, completed_at=completed_at).save()


def staff(store, username, role=roles.MANAGER):
    extra = {"region": store.region} if role == roles.LOGISTICS_MANAGER else {}
    user = make_user(store, username, role=role, **extra)
    if role in roles.STORE_SCOPED_ROLES:
        StaffAssignment(user=user, store=store).save()
    return user


class CalculateDailyRevenueTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store

    def test_counts_pre_tax_card_payments_refunds_and_expenses(self):
        payment = paid_order(self.store, NOW)  # $11.00 with $1.00 tax -> $10.00
        paid_order(self.store, NOW, code="PTS001", method=Payment.LOYALTY_POINTS)  # not money received
        paid_order(self.store, datetime(2026, 11, 16, 20, tzinfo=UTC), code="OLD001")  # another day
        paid_order(make_store("Logan North", self.store.region), NOW, code="OTH001")  # another store
        refund(payment, "5.50", NOW)  # -> $5.00
        StoreExpense(
            store=self.store, category="supplies", amount=Decimal("2.00"), description="Cups", date=TODAY
        ).save()

        row = services.calculate_daily_revenue(self.store.id, TODAY, now=NOW)
        self.assertEqual(
            (row["grossAmount"], row["refundAmount"], row["expenseAmount"], row["netAmount"]),
            (Decimal("10.00"), Decimal("5.00"), Decimal("2.00"), Decimal("3.00")),
        )
        self.assertEqual(Revenue.objects.get(store=self.store, date=TODAY).net_amount, Decimal("3.00"))

    def test_uses_the_stores_local_day(self):
        paid_order(self.store, datetime(2026, 11, 19, 6, 30, tzinfo=UTC))  # 23:30 on the 18th in Denver
        later = datetime(2026, 11, 19, 12, tzinfo=UTC)
        self.assertEqual(services.calculate_daily_revenue(self.store.id, TODAY, now=later)["grossAmount"], 10)
        self.assertEqual(
            services.calculate_daily_revenue(self.store.id, date(2026, 11, 19), now=later)["grossAmount"], 0
        )

    def test_replaces_the_days_row(self):
        services.calculate_daily_revenue(self.store.id, TODAY, now=NOW)
        paid_order(self.store, NOW)
        services.calculate_daily_revenue(self.store.id, TODAY, now=NOW)
        self.assertEqual(Revenue.objects.filter(store=self.store).count(), 1)
        self.assertEqual(Revenue.objects.get(store=self.store).gross_amount, Decimal("10.00"))

    def test_errors(self):
        with self.assertRaises(InvalidInput) as ctx:
            services.calculate_daily_revenue(self.store.id, date(2026, 11, 19), now=NOW)
        self.assertEqual(ctx.exception.code, "date_in_future")
        with self.assertRaises(NotFound):
            services.calculate_daily_revenue("11111111-1111-4111-8111-111111111111", TODAY, now=NOW)


class CloseOutRevenueTests(TestCase):
    def setUp(self):
        self.world = make_world()

    def test_open_store_saves_only_yesterday(self):
        rows = services.close_out_revenue(self.world.store.id, now=NOW)
        self.assertEqual([r["date"] for r in rows], [YESTERDAY])

    def test_store_closed_for_the_day_also_saves_today(self):
        mornings = make_store("Morning Only", self.world.store.region, hours=(time(8), time(12)))
        rows = services.close_out_revenue(mornings.id, now=NOW)  # 13:00, closed until tomorrow
        self.assertEqual([r["date"] for r in rows], [YESTERDAY, TODAY])

    def test_days_with_a_row_are_left_alone(self):
        services.close_out_revenue(self.world.store.id, now=NOW)
        self.assertEqual(services.close_out_revenue(self.world.store.id, now=NOW), [])


class AddStoreExpenseTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.boss = staff(self.store, "boss")

    def add(self, caller=None, **kw):
        fields = dict(category="repair", amount="25.00", description="New nozzle", date=TODAY)
        fields.update(kw)
        return services.add_store_expense(caller or self.boss, self.store.id, now=NOW, **fields)

    def assertRefused(self, exc, code=None, **kw):  # noqa: N802
        with self.assertRaises(exc) as ctx:
            self.add(**kw)
        if code:
            self.assertEqual(ctx.exception.code, code)

    def test_manager_adds_an_expense_and_it_is_audited(self):
        expense = self.add()
        self.assertEqual((expense["category"], expense["amount"], expense["date"]), ("repair", Decimal("25.00"), TODAY))
        entry = AuditLog.objects.get(action="add_store_expense")
        self.assertEqual((entry.user, entry.entity_type, entry.details["amount"]), (self.boss, "storeExpense", "25.00"))

    def test_past_expense_recalculates_that_days_revenue(self):
        self.add(date=YESTERDAY)
        self.assertEqual(Revenue.objects.get(store=self.store, date=YESTERDAY).expense_amount, Decimal("25.00"))
        self.add(date=TODAY)
        self.assertFalse(Revenue.objects.filter(date=TODAY).exists())  # today is saved after closing

    def test_negative_amount_corrects_an_earlier_expense(self):
        self.add(amount="-25.00", description="Correction: nozzle was returned")
        self.assertEqual(StoreExpense.objects.get().amount, Decimal("-25.00"))

    def test_other_modules_add_as_the_store_system(self):
        self.add(caller=STORE_SYSTEM, category="supplies", description="Syrup shipment")
        self.assertIsNone(AuditLog.objects.get(action="add_store_expense").user)

    def test_errors(self):
        self.assertRefused(InvalidInput, "category_invalid", category="food")
        self.assertRefused(InvalidInput, "amount_zero", amount="0")
        self.assertRefused(InvalidInput, "date_in_future", date=date(2026, 11, 19))
        self.assertRefused(InvalidInput, "description_invalid", description="  ")
        self.assertRefused(InvalidInput, "description_invalid", description="x" * 201)
        self.assertFalse(StoreExpense.objects.exists())

    def test_only_managers_and_admins_for_the_store(self):
        other_boss = staff(make_store("Logan North", self.store.region), "elsewhere")
        self.assertRefused(NotFound, "store_not_found", caller=other_boss)
        for role in (roles.REPAIR_STAFF, roles.LOGISTICS_MANAGER, roles.ACCOUNT_USER):
            self.assertRefused(NotPermitted, caller=staff(self.store, role, role=role))
        self.add(caller=staff(self.store, "adm", role=roles.ADMIN))
        self.add(caller=staff(self.store, "root", role=roles.SUPER_ADMIN))


class GetStoreExpensesTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.boss = staff(self.store, "boss")
        for day, category, amount in [
            (YESTERDAY, "supplies", "10.00"),
            (TODAY, "repair", "5.00"),
            (TODAY, "supplies", "1.50"),
        ]:
            services.add_store_expense(
                self.boss, self.store.id, category=category, amount=amount, description="x", date=day, now=NOW
            )

    def test_newest_first_with_totals(self):
        result = services.get_store_expenses(self.boss, self.store.id, YESTERDAY, TODAY)
        self.assertEqual([e["date"] for e in result["expenses"]], [TODAY, TODAY, YESTERDAY])
        self.assertEqual(result["totalsByCategory"]["supplies"], Decimal("11.50"))
        self.assertEqual(result["total"], Decimal("16.50"))

    def test_filter_by_category(self):
        result = services.get_store_expenses(self.boss, self.store.id, YESTERDAY, TODAY, "repair")
        self.assertEqual([e["amount"] for e in result["expenses"]], [Decimal("5.00")])

    def test_errors(self):
        with self.assertRaises(InvalidInput):
            services.get_store_expenses(self.boss, self.store.id, TODAY, YESTERDAY)
        with self.assertRaises(InvalidInput):
            services.get_store_expenses(self.boss, self.store.id, date(2024, 1, 1), TODAY)  # over two years
        with self.assertRaises(InvalidInput):
            services.get_store_expenses(self.boss, self.store.id, YESTERDAY, TODAY, "food")
        with self.assertRaises(NotPermitted):
            services.get_store_expenses(
                staff(self.store, "fix", role=roles.REPAIR_STAFF), self.store.id, YESTERDAY, TODAY
            )


class GetRevenueReportTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.north = make_store("Logan North", self.store.region)
        self.boss = staff(self.store, "boss")
        for store, day, gross in [
            (self.store, date(2026, 11, 2), "100.00"),  # Monday
            (self.store, date(2026, 11, 3), "50.00"),
            (self.store, date(2026, 11, 10), "20.00"),
            (self.store, date(2026, 10, 30), "7.00"),  # previous period
            (self.north, date(2026, 11, 2), "40.00"),
        ]:
            Revenue(store=store, date=day, gross_amount=gross, refund_amount=0, expense_amount=0).save()

    def report(self, caller=None, **kw):
        kw.setdefault("store_id", self.store.id)
        return services.get_revenue_report(caller or self.boss, date(2026, 11, 2), date(2026, 11, 15), now=NOW, **kw)

    def test_groups_by_day_week_and_month(self):
        self.assertEqual(len(self.report()["periods"]), 3)
        weeks = self.report(group_by="week")["periods"]
        self.assertEqual(
            [(p["startDate"], p["grossAmount"]) for p in weeks], [(date(2026, 11, 2), 150), (date(2026, 11, 9), 20)]
        )
        months = self.report(group_by="month")["periods"]
        self.assertEqual([(p["startDate"], p["grossAmount"]) for p in months], [(date(2026, 11, 1), 170)])

    def test_total_previous_period_and_change(self):
        report = self.report()
        self.assertEqual((report["total"]["grossAmount"], report["total"]["netAmount"]), (170, 170))
        self.assertEqual(report["previousPeriod"]["startDate"], date(2026, 10, 19))
        self.assertEqual((report["previousPeriod"]["grossAmount"], report["change"]["grossAmount"]), (7, 163))
        self.assertIsNone(report["stores"])

    def test_today_is_calculated_live_without_saving(self):
        paid_order(self.store, NOW)
        report = services.get_revenue_report(self.boss, TODAY, TODAY, store_id=self.store.id, now=NOW)
        self.assertEqual(report["total"]["grossAmount"], Decimal("10.00"))
        self.assertFalse(Revenue.objects.filter(date=TODAY).exists())

    def test_super_admin_sees_every_store_and_each_stores_totals(self):
        root = staff(self.store, "root", role=roles.SUPER_ADMIN)
        report = self.report(caller=root, store_id=None)
        self.assertEqual(report["total"]["grossAmount"], 210)
        self.assertEqual(
            {s["storeName"]: s["grossAmount"] for s in report["stores"]}, {"Logan Main": 170, "Logan North": 40}
        )

    def test_manager_without_a_store_gets_their_own(self):
        self.assertEqual(self.report(store_id=None)["total"]["grossAmount"], 170)

    def test_errors(self):
        with self.assertRaises(InvalidInput):
            self.report(group_by="year")
        with self.assertRaises(NotFound):
            self.report(store_id=self.north.id)
        for role in (roles.LOGISTICS_MANAGER, roles.REPAIR_STAFF):
            with self.assertRaises(NotPermitted):
                self.report(caller=staff(self.store, role, role=role))


@override_settings(PAYMENT_PROVIDER="fake")
class RevenueApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.client = APIClient()
        self.client.force_authenticate(staff(self.store, "boss"))

    def test_add_and_list_expenses(self):
        today = services._local_date(self.store, datetime.now(UTC)).isoformat()
        url = f"/api/v1/stores/{self.store.id}/expenses/"
        body = {"category": "supplies", "amount": "12.50", "description": "Lids", "date": today}
        res = self.client.post(url, body, format="json")
        self.assertEqual((res.status_code, res.json()["amount"]), (201, "12.50"), res.data)
        res = self.client.get(url, {"startDate": today, "endDate": today})
        self.assertEqual((res.status_code, res.json()["total"]), (200, "12.50"))

    def test_revenue_report(self):
        res = self.client.get("/api/v1/revenue/", {"startDate": "2026-11-01", "endDate": "2026-11-07"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.json()["total"]["netAmount"], "0.00")

    def test_customers_and_guests_are_refused(self):
        customer = APIClient()
        customer.force_authenticate(make_user(self.store, "alice"))
        self.assertEqual(
            customer.get("/api/v1/revenue/", {"startDate": "2026-11-01", "endDate": "2026-11-07"}).status_code, 403
        )
        self.assertEqual(APIClient().get(f"/api/v1/stores/{self.store.id}/expenses/").status_code, 401)
