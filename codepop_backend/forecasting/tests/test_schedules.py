"""GetSupplyForecast, the supply schedule functions, and the hub's nightly scheduled shipments."""

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.test import TestCase

from catalog.models import Shipment
from catalog.services import store_today
from catalog.tests.factories import (
    NEW_YORK,
    hub_stock,
    make_hub,
    make_logistics,
    make_region,
    make_staff,
    make_super_admin,
)
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user, make_world
from forecasting.models import SupplySchedule
from forecasting.services import (
    add_months,
    create_scheduled_shipments,
    delete_supply_schedule,
    delivery_dates,
    get_supply_forecast,
    get_supply_schedules,
    run_supply_forecast,
    save_supply_schedule,
)
from forecasting.tests.factories import add_usage
from users import roles

UNKNOWN_ID = "00000000-0000-4000-8000-000000000999"


class ScheduleTestCase(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.coke = self.world.ingredients["coke"]
        self.vanilla = self.world.ingredients["vanilla"]
        self.hub = make_hub(self.world.region)
        self.logistics = make_logistics(self.store, self.world.region)
        self.manager = make_staff(self.store, "mgr", roles.MANAGER)
        self.today = store_today(self.store)

    def assertCode(self, exc_class, code, fn, *args, **kwargs):  # noqa: N802 - unittest naming
        with self.assertRaises(exc_class) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)

    def save(self, caller=None, **kwargs):
        args = {
            "store_id": self.store.id,
            "ingredient_id": self.coke.id,
            "supply_hub_id": self.hub.id,
            "quantity": "50",
            "frequency": "weekly",
        }
        args.update(kwargs)
        return save_supply_schedule(caller or self.logistics, **args)


class DeliveryDateTests(TestCase):
    def schedule(self, frequency, start):
        return SupplySchedule(frequency=frequency, start_date=start)

    def test_daily_weekly_and_biweekly(self):
        start = date(2026, 11, 2)
        self.assertEqual(len(delivery_dates(self.schedule("daily", start), date(2026, 11, 10), date(2026, 11, 12))), 3)
        self.assertEqual(
            delivery_dates(self.schedule("weekly", start), date(2026, 11, 10), date(2026, 11, 30)),
            [date(2026, 11, 16), date(2026, 11, 23), date(2026, 11, 30)],
        )
        self.assertEqual(
            delivery_dates(self.schedule("biweekly", start), date(2026, 11, 3), date(2026, 11, 29)),
            [date(2026, 11, 16)],
        )
        self.assertEqual(delivery_dates(self.schedule("weekly", date(2027, 1, 1)), start, date(2026, 12, 1)), [])

    def test_monthly_keeps_the_day_or_uses_the_months_last_day(self):
        self.assertEqual(add_months(date(2027, 1, 31), 1), date(2027, 2, 28))
        self.assertEqual(add_months(date(2026, 11, 15), 2), date(2027, 1, 15))
        self.assertEqual(
            delivery_dates(self.schedule("monthly", date(2026, 10, 31)), date(2026, 11, 1), date(2027, 1, 31)),
            [date(2026, 11, 30), date(2026, 12, 31), date(2027, 1, 31)],
        )


class SaveSupplyScheduleTests(ScheduleTestCase):
    def test_create_then_update(self):
        with mock.patch("common.events.audit") as audit:
            created = self.save(start_date=self.today + timedelta(days=2))
            schedule = created["schedule"]
            self.assertEqual((schedule["frequency"], schedule["quantity"]), ("weekly", Decimal("50")))
            self.assertEqual(schedule["id"], SupplySchedule.deterministic_id_for(self.store.id, self.coke.id))
            self.assertLess(created["distanceMiles"], 5)
            updated = self.save(schedule_id=schedule["id"], quantity="80", frequency="biweekly")
        self.assertEqual(updated["schedule"]["startDate"], self.today + timedelta(days=2))  # kept
        self.assertEqual(updated["schedule"]["quantity"], Decimal("80"))
        self.assertEqual(audit.call_args.kwargs["details"]["before"]["quantity"], "50.00")
        self.assertEqual(SupplySchedule.objects.count(), 1)

    def test_warns_when_below_the_forecast(self):
        add_usage(self.store, self.coke, days=90, per_day=10)
        run_supply_forecast(None, [self.store.id], [self.coke.id])
        self.assertIn("suggests 70.00", self.save(quantity="50")["warning"])
        self.assertIsNone(self.save(schedule_id=SupplySchedule.objects.get().id, quantity="70")["warning"])

    def test_a_hub_in_another_region_within_the_limit(self):
        boise = make_hub(make_region("G"), "Boise Supply Hub", ("43.615000", "-116.202300"))
        self.assertEqual(self.save(supply_hub_id=boise.id)["schedule"]["supplyHubName"], "Boise Supply Hub")

    # --- errors -----------------------------------------------------------------------------
    def test_store_ingredient_hub_or_schedule_not_found(self):
        self.assertCode(NotFound, "store_not_found", self.save, store_id=UNKNOWN_ID)
        self.assertCode(NotFound, "ingredient_not_found", self.save, ingredient_id=UNKNOWN_ID)
        self.assertCode(NotFound, "hub_not_found", self.save, supply_hub_id=UNKNOWN_ID)
        self.assertCode(NotFound, "schedule_not_found", self.save, schedule_id=UNKNOWN_ID)

    def test_schedule_for_another_store_or_item(self):
        schedule = self.save()["schedule"]
        self.assertCode(
            InvalidInput, "schedule_mismatch", self.save, schedule_id=schedule["id"], ingredient_id=self.vanilla.id
        )

    def test_hub_more_than_1000_miles_away(self):
        far = make_hub(make_region("B"), "New York Supply Hub", NEW_YORK)
        self.assertCode(InvalidInput, "hub_too_far", self.save, supply_hub_id=far.id)

    def test_one_schedule_per_store_and_item(self):
        self.save()
        self.assertCode(Conflict, "schedule_exists", self.save, quantity="10")

    def test_bad_quantity_frequency_or_start_date(self):
        self.assertCode(InvalidInput, "quantity_invalid", self.save, quantity="0")
        self.assertCode(InvalidInput, "frequency_invalid", self.save, frequency="hourly")
        self.assertCode(InvalidInput, "date_in_past", self.save, start_date=self.today - timedelta(days=1))

    def test_caller_not_permitted(self):
        other_logistics = make_logistics(self.store, make_region("A"), "logistics.a")
        for caller in (self.manager, make_user(self.store, "alice"), other_logistics):
            self.assertCode(NotPermitted, "not_permitted", self.save, caller)
        self.save(make_super_admin(self.store))


class GetAndDeleteSchedulesTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.north = make_store("Logan North", self.world.region)
        self.save(ingredient_id=self.vanilla.id)
        self.save()
        self.save(store_id=self.north.id)

    def test_sorted_by_store_then_item_and_scoped(self):
        everything = get_supply_schedules(self.logistics)
        self.assertEqual(
            [(s["storeName"], s["ingredientName"]) for s in everything],
            [("Logan Main", "Coke"), ("Logan Main", "Vanilla"), ("Logan North", "Coke")],
        )
        self.assertEqual(len(get_supply_schedules(self.manager)), 2)  # only the manager's store
        self.assertEqual(len(get_supply_schedules(self.logistics, ingredient_ids=[self.vanilla.id])), 1)
        self.assertEqual(len(get_supply_schedules(self.logistics, supply_hub_id=self.hub.id)), 3)

    def test_get_errors(self):
        self.assertCode(NotFound, "store_not_found", get_supply_schedules, self.logistics, UNKNOWN_ID)
        self.assertCode(NotFound, "hub_not_found", get_supply_schedules, self.logistics, None, UNKNOWN_ID)
        self.assertCode(
            NotFound, "ingredient_not_found", get_supply_schedules, self.logistics, None, None, [UNKNOWN_ID]
        )
        self.assertCode(NotPermitted, "not_permitted", get_supply_schedules, self.manager, self.north.id)
        self.assertCode(NotPermitted, "not_permitted", get_supply_schedules, make_user(self.store, "alice"))

    def test_delete(self):
        schedule_id = SupplySchedule.objects.get(store=self.store, ingredient=self.coke).id
        self.assertCode(NotPermitted, "not_permitted", delete_supply_schedule, self.manager, schedule_id)
        other_manager = make_staff(self.north, "mgr2", roles.MANAGER)
        self.assertCode(NotFound, "schedule_not_found", delete_supply_schedule, other_manager, schedule_id)
        self.assertCode(NotFound, "schedule_not_found", delete_supply_schedule, self.logistics, UNKNOWN_ID)
        self.assertTrue(delete_supply_schedule(self.logistics, schedule_id))
        self.assertFalse(SupplySchedule.objects.filter(id=schedule_id).exists())
        self.assertEqual(self.save()["schedule"]["id"], schedule_id)  # a new schedule reuses the id


class GetSupplyForecastTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        add_usage(self.store, self.coke, days=90, per_day=10)
        run_supply_forecast(None, [self.store.id])

    def item(self, result, name):
        return next(i for i in result["items"] if i["name"] == name)

    def test_forecast_with_stock_schedule_shortfall_and_suggestions(self):
        coke = self.item(get_supply_forecast(self.logistics, self.store.id), "Coke")
        self.assertEqual((len(coke["periods"]), coke["totalPredicted"]), (30, Decimal("300.00")))
        self.assertEqual(
            (coke["currentQuantity"], coke["predictedRunOutDate"]), (Decimal("100"), self.today + timedelta(days=9))
        )
        self.assertEqual(coke["expectedShortfall"], Decimal("200.00"))  # 300 used - 100 on hand
        self.assertEqual(
            coke["suggestedQuantities"],
            {
                "daily": Decimal("10.00"),
                "weekly": Decimal("70.00"),
                "biweekly": Decimal("140.00"),
                "monthly": Decimal("300.00"),
            },
        )
        self.assertEqual((coke["modelType"], coke["note"]), ("baseline", None))

        self.save(quantity="50", start_date=self.today)  # 5 weekly deliveries in the 30 days
        coke = self.item(get_supply_forecast(self.logistics, self.store.id), "Coke")
        self.assertEqual((coke["scheduledDeliveries"], coke["expectedShortfall"]), (Decimal("250"), Decimal("0")))

    def test_items_without_a_forecast_say_why(self):
        vanilla = self.item(get_supply_forecast(self.manager), "Vanilla")
        self.assertEqual((vanilla["periods"], vanilla["predictedRunOutDate"]), ([], None))
        self.assertIn("at least 60 days", vanilla["note"])

    def test_group_by_week_and_a_shorter_range(self):
        result = get_supply_forecast(
            self.logistics, self.store.id, [self.coke.id], self.today, self.today + timedelta(days=13), "week"
        )
        coke = result["items"][0]
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(sum(p["predictedQuantity"] for p in coke["periods"]), Decimal("140.00"))
        self.assertTrue(all(p["date"].weekday() == 0 for p in coke["periods"]))  # weeks start on Monday

    # --- errors -----------------------------------------------------------------------------
    def test_errors(self):
        self.assertCode(NotFound, "store_not_found", get_supply_forecast, self.logistics, UNKNOWN_ID)
        self.assertCode(NotFound, "ingredient_not_found", get_supply_forecast, self.logistics, None, [UNKNOWN_ID])
        yesterday, too_late = self.today - timedelta(days=1), self.today + timedelta(days=30)
        self.assertCode(InvalidInput, "dates_out_of_range", get_supply_forecast, self.logistics, None, None, yesterday)
        self.assertCode(
            InvalidInput, "dates_out_of_range", get_supply_forecast, self.logistics, None, None, None, too_late
        )
        self.assertCode(
            InvalidInput, "group_by_invalid", get_supply_forecast, self.logistics, None, None, None, None, "month"
        )

    def test_caller_not_permitted(self):
        north = make_store("Logan North", self.world.region)
        self.assertCode(NotPermitted, "not_permitted", get_supply_forecast, self.manager, north.id)
        self.assertCode(NotPermitted, "not_permitted", get_supply_forecast, make_user(self.store, "alice"))
        self.assertCode(NotPermitted, "not_permitted", get_supply_forecast, None)


class ScheduledShipmentTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        hub_stock(self.hub, self.coke, 100)
        self.save(frequency="daily", quantity="20", start_date=self.today)
        self.save(ingredient_id=self.vanilla.id, frequency="daily", quantity="5", start_date=self.today)  # hub has none

    def test_one_shipment_per_hub_and_store_for_tomorrow_and_safe_to_repeat(self):
        with mock.patch("notifications.services.notify") as notify:
            created = create_scheduled_shipments()
        self.assertEqual(len(created), 1)
        shipment = Shipment.objects.get()
        self.assertEqual((shipment.status, shipment.scheduled_date), ("planned", self.today + timedelta(days=1)))
        self.assertEqual(sorted(i["name"] for i in created[0]["items"]), ["Coke", "Vanilla"])
        self.assertEqual(created[0]["shortItems"][0]["name"], "Vanilla")  # created anyway; logistics told
        self.assertEqual(notify.call_args.args[0], [self.logistics])
        self.assertEqual(create_scheduled_shipments(), [])  # the second run finds both items already sent
        self.assertEqual(Shipment.objects.count(), 1)

    def test_only_schedules_due_that_day(self):
        SupplySchedule.objects.update(frequency="weekly", start_date=self.today + timedelta(days=3))
        self.assertEqual(create_scheduled_shipments(), [])
        self.assertEqual(len(create_scheduled_shipments(for_date=self.today + timedelta(days=3))), 1)
