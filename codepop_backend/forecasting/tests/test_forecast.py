"""The baseline model, usage history, and RunSupplyForecast (one test per LLD error)."""

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.test import TestCase

from catalog.models import Inventory
from catalog.services import check_inventory, record_inventory_change, store_today
from catalog.tests.factories import make_logistics, make_region, make_staff, make_super_admin
from common.errors import NotFound, NotPermitted, ProviderUnavailable
from common.testing import make_store, make_user, make_world
from forecasting import baseline
from forecasting.models import SupplyForecast
from forecasting.services import (
    import_supply_usage_csv,
    latest_forecasts,
    predicted_run_out_dates,
    run_supply_forecast,
    start_supply_forecast,
    usage_history,
)
from forecasting.tests.factories import add_usage, usage_csv
from users import roles

UNKNOWN_ID = "00000000-0000-4000-8000-000000000999"


class BaselineModelTests(TestCase):
    def history(self, days, value_for):
        start = date(2026, 1, 5)  # a Monday
        return {start + timedelta(days=n): Decimal(value_for(start + timedelta(days=n))) for n in range(days)}

    def test_predicts_each_weekdays_average(self):
        history = self.history(60, lambda d: 20 if d.weekday() == 5 else 10)  # busy Saturdays
        predictions = baseline.fit_and_predict(history, date(2026, 3, 9), 7)
        self.assertEqual(
            [p.predicted for p in predictions], [Decimal("10.00")] * 5 + [Decimal("20.00"), Decimal("10.00")]
        )
        self.assertTrue(all(p.lower == p.predicted == p.upper for p in predictions))  # no noise, no spread

    def test_interval_is_ordered_and_never_below_zero(self):
        history = self.history(60, lambda d: 0 if d.day % 3 else 9)  # mostly zero, spiky
        for p in baseline.fit_and_predict(history, date(2026, 3, 9)):
            self.assertTrue(Decimal("0") <= p.lower <= p.predicted <= p.upper)
        self.assertEqual(len(baseline.fit_and_predict(history, date(2026, 3, 9))), 30)

    def test_accuracy_compares_with_repeating_last_month(self):
        steady = baseline.accuracy(self.history(90, lambda d: 10))
        self.assertEqual(steady, {"mape": 0.0, "lastMonthMape": 0.0})
        growing = baseline.accuracy(self.history(90, lambda d: 10 + d.toordinal() % 7))
        self.assertIsNotNone(growing["mape"])
        self.assertFalse(baseline.much_worse_than_last_month({"mape": 0.2, "lastMonthMape": 0.2}))
        self.assertTrue(baseline.much_worse_than_last_month({"mape": 0.5, "lastMonthMape": 0.2}))


class ForecastTestCase(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.coke = self.world.ingredients["coke"]
        self.vanilla = self.world.ingredients["vanilla"]
        self.logistics = make_logistics(self.store, self.world.region)
        self.today = store_today(self.store)


class UsageHistoryTests(ForecastTestCase):
    def test_history_ends_yesterday_and_skips_items_without_data(self):
        add_usage(self.store, self.coke, days=5, per_day=10)
        inv = Inventory.objects.get(store=self.store, ingredient=self.coke)
        record_inventory_change(inv, Decimal("-4"), "waste")  # today: not history yet
        history = usage_history(self.store, [self.coke.id, self.vanilla.id])
        self.assertEqual(len(history[self.coke.id]), 5)
        self.assertNotIn(self.vanilla.id, history)
        self.assertNotIn(self.today, history[self.coke.id])

    def test_own_usage_replaces_the_imported_day(self):
        add_usage(self.store, self.coke, days=3, per_day=10)
        inv = Inventory.objects.get(store=self.store, ingredient=self.coke)
        usage = record_inventory_change(inv, Decimal("-7"), "waste")
        yesterday = self.today - timedelta(days=1)
        type(usage).objects.filter(id=usage.id).update(created_at=usage.created_at - timedelta(days=1))
        self.assertEqual(usage_history(self.store, [self.coke.id])[self.coke.id][yesterday], Decimal("7"))


class RunSupplyForecastTests(ForecastTestCase):
    def test_forecasts_30_days_for_series_with_enough_history(self):
        csv_import = add_usage(self.store, self.coke, days=90, per_day=10)
        add_usage(self.store, self.vanilla, days=20, per_day=2)
        result = run_supply_forecast(self.logistics, [self.store.id], import_id=csv_import.id)
        self.assertEqual(result["seriesForecast"], 1)
        self.assertEqual(
            [
                (s["ingredientId"], s["daysOfHistory"])
                for s in result["skipped"]
                if s["ingredientId"] == self.vanilla.id
            ],
            [(self.vanilla.id, 20)],
        )
        rows = SupplyForecast.objects.filter(store=self.store, ingredient=self.coke).order_by("date")
        self.assertEqual(rows.count(), 30)
        self.assertEqual((rows[0].date, rows[29].date), (self.today, self.today + timedelta(days=29)))
        self.assertEqual({r.model_type for r in rows}, {"baseline"})
        self.assertEqual({r.csv_import_id for r in rows}, {csv_import.id})
        self.assertEqual(len({r.created_at for r in rows}), 1)
        self.assertEqual(rows[0].predicted_quantity, Decimal("10.00"))

    def test_readers_use_only_the_latest_run(self):
        add_usage(self.store, self.coke, days=90, per_day=10)
        run_supply_forecast(None, [self.store.id], [self.coke.id])
        add_usage(self.store, self.coke, days=90, per_day=4)  # replaces the history
        run_supply_forecast(None, [self.store.id], [self.coke.id])
        forecasts, _ = latest_forecasts([self.store.id])
        rows = forecasts[(self.store.id, self.coke.id)]
        self.assertEqual(len(rows), 30)
        self.assertEqual({r.predicted_quantity for r in rows}, {Decimal("4.00")})

    def test_run_out_date_in_check_inventory_for_staff(self):
        add_usage(self.store, self.coke, days=90, per_day=10)  # the store has 100: about 10 days left
        run_supply_forecast(None, [self.store.id], [self.coke.id])
        self.assertEqual(
            predicted_run_out_dates(self.store, {self.coke.id: Decimal("100"), self.vanilla.id: Decimal("5")}),
            {self.coke.id: self.today + timedelta(days=9), self.vanilla.id: None},
        )
        manager = make_staff(self.store, "mgr", roles.MANAGER)
        stock = check_inventory(manager, self.store.id, ingredient_ids=[self.coke.id])
        self.assertEqual(stock["ingredients"][0]["predictedRunOutDate"], self.today + timedelta(days=9))
        self.assertNotIn("predictedRunOutDate", check_inventory(None, self.store.id)["ingredients"][0])

    def test_an_import_queues_a_forecast(self):
        rows = [(self.store.address, "Coke", (self.today - timedelta(days=n)).isoformat(), "6") for n in range(1, 70)]
        with self.captureOnCommitCallbacks(execute=True):
            result = import_supply_usage_csv(self.logistics, usage_csv(rows))
        forecast = SupplyForecast.objects.filter(store=self.store, ingredient=self.coke)
        self.assertEqual(forecast.count(), 30)
        self.assertEqual(forecast.first().csv_import_id, result["id"])

    def test_dashboard_start_queues_the_run(self):
        add_usage(self.store, self.coke, days=90, per_day=10)
        result = start_supply_forecast(self.logistics)  # the region's stores
        self.assertEqual((result["queued"], result["storeIds"]), (True, [str(self.store.id)]))
        self.assertTrue(SupplyForecast.objects.filter(store=self.store).exists())  # tests run jobs inline

    def test_dashboard_start_when_the_queue_is_down(self):
        with mock.patch("forecasting.tasks.run_supply_forecast.delay", side_effect=ConnectionError):
            with self.assertRaises(ProviderUnavailable):
                start_supply_forecast(self.logistics)

    # --- errors -----------------------------------------------------------------------------
    def test_store_ingredient_or_import_not_found(self):
        for kwargs, code in (
            ({"store_ids": [UNKNOWN_ID]}, "store_not_found"),
            ({"ingredient_ids": [UNKNOWN_ID]}, "ingredient_not_found"),
            ({"import_id": UNKNOWN_ID}, "import_not_found"),
        ):
            with self.assertRaises(NotFound) as ctx:
                run_supply_forecast(self.logistics, **kwargs)
            self.assertEqual(ctx.exception.code, code)

    def test_caller_not_permitted(self):
        other_region = make_store("Phoenix Central", make_region("F"))
        for caller, store_ids in (
            (make_staff(self.store, "mgr", roles.MANAGER), None),
            (make_user(self.store, "alice"), None),
            (self.logistics, [other_region.id]),
        ):
            with self.assertRaises(NotPermitted):
                run_supply_forecast(caller, store_ids)
        run_supply_forecast(make_super_admin(self.store), [other_region.id])  # allowed everywhere
