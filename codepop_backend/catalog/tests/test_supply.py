"""CheckForecastedShortages, shipment previews, and the dashboard reads (supply locations, hub
inventory, shipment lists)."""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from catalog.models import Inventory, Shipment
from catalog.services import (
    check_all_forecasted_shortages,
    check_forecasted_shortages,
    create_shipment,
    get_hub_inventory,
    get_shipments,
    get_supply_locations,
    record_inventory_change,
    store_today,
)
from catalog.tests.factories import (
    NEW_YORK,
    hub_stock,
    make_hub,
    make_logistics,
    make_region,
    make_shipment,
    make_staff,
    make_super_admin,
)
from common.errors import InvalidInput, NotFound, NotPermitted
from common.scheduling import collect_periodic_tasks
from common.testing import make_store, make_user, make_world
from forecasting.services import run_supply_forecast
from forecasting.tests.factories import add_usage
from notifications import services as notifications
from users import roles

BOISE = ("43.615000", "-116.202300")


class SupplyTestCase(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.coke = self.world.ingredients["coke"]
        self.vanilla = self.world.ingredients["vanilla"]
        self.hub = make_hub(self.world.region)
        self.manager = make_staff(self.store, "mgr", roles.MANAGER)
        self.admin = make_staff(self.store, "adm", roles.ADMIN)
        self.logistics = make_logistics(self.store, self.world.region)
        self.today = store_today(self.store)

    def assertCode(self, exc_class, code, fn, *args, **kwargs):  # noqa: N802 - unittest naming
        with self.assertRaises(exc_class) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)


class ForecastedShortageTests(SupplyTestCase):
    def setUp(self):
        super().setUp()
        add_usage(self.store, self.coke, days=90, per_day=10)
        add_usage(self.store, self.vanilla, days=90, per_day=1)
        run_supply_forecast(None, [self.store.id])
        inv = Inventory.objects.get(store=self.store, ingredient=self.coke)
        record_inventory_change(inv, Decimal("-85"), "waste")  # 15 left at 10 a day: runs out tomorrow

    def test_reports_items_running_out_within_two_days(self):
        with mock.patch("notifications.services.notify") as notify:
            result = check_forecasted_shortages(None, self.store.id)
        self.assertEqual(
            [(s["name"], s["quantity"], s["predictedRunOutDate"]) for s in result["shortages"]],
            [("Coke", Decimal("15"), self.today + timedelta(days=1))],
        )
        self.assertEqual(result["reported"], 1)
        self.assertEqual(set(notify.call_args.args[0]), {self.manager, self.admin})
        self.assertEqual(notify.call_args.args[1], notifications.LOW_STOCK)
        self.assertEqual(notify.call_args.kwargs["ingredients"], [self.coke])

    def test_a_larger_window_from_the_dashboard(self):
        result = check_forecasted_shortages(self.manager, self.store.id, days_ahead=30)
        self.assertIn("Coke", [s["name"] for s in result["shortages"]])

    def test_a_shipment_arriving_in_time_covers_it(self):
        make_shipment(self.store, [(self.coke, 50)], hub=self.hub, days_ahead=0)  # arrives today
        self.assertEqual(check_forecasted_shortages(None, self.store.id)["shortages"], [])

    def test_a_shipment_arriving_too_late_does_not(self):
        make_shipment(self.store, [(self.coke, 50)], hub=self.hub, days_ahead=1)  # the run-out day
        self.assertEqual(len(check_forecasted_shortages(None, self.store.id)["shortages"]), 1)

    def test_not_reported_again_within_24_hours(self):
        with mock.patch("notifications.services.already_reported_ingredients", return_value={self.coke.id}) as seen:
            with mock.patch("notifications.services.notify") as notify:
                result = check_forecasted_shortages(None, self.store.id)
        self.assertEqual((len(result["shortages"]), result["reported"]), (1, 0))
        notify.assert_not_called()
        hours_back = (timezone.now() - seen.call_args.kwargs["since"]).total_seconds() / 3600
        self.assertAlmostEqual(hours_back, 24, delta=0.1)

    # --- errors -----------------------------------------------------------------------------
    def test_store_not_found(self):
        self.assertCode(
            NotFound, "store_not_found", check_forecasted_shortages, None, "00000000-0000-4000-8000-000000000999"
        )

    def test_no_forecast_tells_the_managers(self):
        other = make_store("Logan North", self.world.region)
        other_manager = make_staff(other, "mgr2", roles.MANAGER)
        with mock.patch("notifications.services.notify") as notify:
            self.assertCode(NotFound, "no_forecast", check_forecasted_shortages, None, other.id)
        self.assertEqual(notify.call_args.args[0], [other_manager])
        self.assertIn("forecasts are missing", notify.call_args.args[2])

    def test_days_ahead_must_be_1_to_30(self):
        self.assertCode(InvalidInput, "days_ahead_invalid", check_forecasted_shortages, None, self.store.id, 0)
        self.assertCode(InvalidInput, "days_ahead_invalid", check_forecasted_shortages, None, self.store.id, "soon")

    def test_caller_not_permitted(self):
        for caller in (
            self.logistics,
            make_user(self.store, "alice"),
            make_staff(self.store, "fixit", roles.REPAIR_STAFF),
        ):
            self.assertCode(NotPermitted, "not_permitted", check_forecasted_shortages, caller, self.store.id)

    def test_daily_job_checks_every_store_and_keeps_going(self):
        make_store("Logan North", self.world.region)  # no forecast: told, then skipped
        self.assertEqual(check_all_forecasted_shortages(), 1)


class ShipmentPreviewTests(SupplyTestCase):
    def test_preview_checks_everything_and_saves_nothing(self):
        hub_stock(self.hub, self.coke, 100)
        make_shipment(self.store, [(self.coke, 30)], hub=self.hub)
        preview = create_shipment(
            self.logistics,
            store_id=self.store.id,
            scheduled_date=self.today,
            items=[(self.coke.id, "20")],
            supply_hub_id=self.hub.id,
            preview=True,
        )
        self.assertTrue(preview["preview"])
        self.assertEqual(preview["items"][0]["hubAvailable"], Decimal("70"))
        self.assertLess(preview["distanceMiles"], 5)
        self.assertEqual(Shipment.objects.count(), 1)
        with self.assertRaises(InvalidInput):
            create_shipment(
                self.logistics,
                store_id=self.store.id,
                scheduled_date=self.today,
                items=[(self.coke.id, "80")],
                supply_hub_id=self.hub.id,
                preview=True,
            )


class DashboardReadTests(SupplyTestCase):
    def setUp(self):
        super().setUp()
        self.boise = make_hub(make_region("G"), "Boise Supply Hub", BOISE)
        self.new_york = make_hub(make_region("B"), "New York Supply Hub", NEW_YORK)
        self.north = make_store("Logan North", self.world.region)
        self.phoenix = make_store("Phoenix Central", make_region("F"), lat="33.448", lng="-112.074")

    def test_locations_for_each_role(self):
        mine = get_supply_locations(self.logistics)
        self.assertEqual(mine["region"]["id"], self.world.region.id)
        self.assertEqual([s["name"] for s in mine["stores"]], ["Logan Main", "Logan North"])
        self.assertEqual([h["name"] for h in mine["hubs"]], ["Logan Supply Hub", "Boise Supply Hub"])  # NY too far
        self.assertTrue(mine["hubs"][0]["inYourRegion"])
        managed = get_supply_locations(self.manager)
        self.assertEqual(([s["name"] for s in managed["stores"]], managed["hubs"]), (["Logan Main"], []))
        self.assertEqual(len(get_supply_locations(make_super_admin(self.store))["hubs"]), 3)
        self.assertCode(NotPermitted, "not_permitted", get_supply_locations, make_user(self.store, "alice"))

    def test_hub_inventory_shows_what_planned_shipments_leave(self):
        hub_stock(self.hub, self.coke, 100)
        make_shipment(self.store, [(self.coke, 30)], hub=self.hub)
        stock = get_hub_inventory(self.logistics, self.hub.id)
        self.assertEqual(
            [(i["name"], i["quantity"], i["available"]) for i in stock["items"]],
            [("Coke", Decimal("100"), Decimal("70"))],
        )
        get_hub_inventory(self.logistics, self.boise.id)  # another region, within reach
        self.assertCode(NotPermitted, "not_permitted", get_hub_inventory, self.logistics, self.new_york.id)
        self.assertCode(NotPermitted, "not_permitted", get_hub_inventory, self.manager, self.hub.id)
        self.assertCode(
            NotFound, "hub_not_found", get_hub_inventory, self.logistics, "00000000-0000-4000-8000-000000000999"
        )

    def test_shipments_are_scoped_and_filtered(self):
        mine = make_shipment(self.store, [(self.coke, 5)], hub=self.hub, status="in_transit")
        make_shipment(self.north, [(self.coke, 5)], hub=self.hub)
        make_shipment(self.phoenix, [(self.coke, 5)], supplier="Desert Syrups")
        self.assertEqual([s["id"] for s in get_shipments(self.manager)], [mine.id])
        self.assertEqual(len(get_shipments(self.logistics)), 2)
        self.assertEqual(len(get_shipments(make_super_admin(self.store))), 3)
        in_transit = get_shipments(self.logistics, statuses=["in_transit"])
        self.assertEqual(
            [(s["storeName"], s["supplyHubName"]) for s in in_transit], [("Logan Main", "Logan Supply Hub")]
        )
        self.assertCode(InvalidInput, "status_invalid", get_shipments, self.logistics, statuses=["lost"])
        self.assertCode(NotPermitted, "not_permitted", get_shipments, make_user(self.store, "alice"))


class ScheduledJobTests(TestCase):
    def test_supply_jobs_are_on_the_beat_schedule(self):
        schedule = collect_periodic_tasks()
        for key in (
            "catalog.check_forecasted_shortages",
            "forecasting.nightly_supply_forecast",
            "forecasting.create_scheduled_shipments",
        ):
            self.assertIn(key, schedule)
