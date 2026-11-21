"""Tests for PlanRepairRoute, including the 50-stops-in-3-seconds requirement."""

import os
import time
from datetime import timedelta
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from catalog.services import store_today
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_store, make_user
from maintenance import routing, services
from maintenance.models import Machine
from maintenance.tests.factories import make_machine, make_staff, make_visit
from users import roles
from users.models import StaffAssignment

DAY = timedelta(days=1)


class RouteTestCase(TestCase):
    def setUp(self):
        # Three stores on one north-south line: Logan, then about 7 and 14 miles north of it.
        self.logan = make_store("Logan", lat="41.737", lng="-111.834")
        self.middle = make_store("Middle", lat="41.837", lng="-111.834")
        self.far = make_store("Far", lat="41.937", lng="-111.834")
        self.repair = make_staff(self.logan)
        for store in (self.middle, self.far):
            StaffAssignment(user=self.repair, store=store).save()
        self.now = timezone.now()
        self.today = store_today(self.logan)

    def visit(self, store, due_in_days=0, scheduled_in_days=0, **machine):
        """A visit for the caller at a new machine. Due today by default, so its stop is required."""
        made = make_machine(store, service_due_by=self.now + due_in_days * DAY, **machine)
        return make_visit(made, assigned_to=self.repair, scheduled_date=self.today + scheduled_in_days * DAY)

    def plan(self, **kwargs):
        return services.plan_repair_route(self.repair, kwargs.pop("date", self.today), **kwargs)

    def names(self, route):
        return [stop["store"]["name"] for stop in route["stops"]]


class PlanRepairRouteTests(RouteTestCase):
    def test_stops_are_ordered_to_cut_driving(self):
        for store in (self.far, self.logan, self.middle):
            self.visit(store)
        south_of_logan = {"start_latitude": 41.70, "start_longitude": -111.834}
        route = self.plan(**south_of_logan)
        self.assertEqual(self.names(route), ["Logan", "Middle", "Far"])

        north_of_far = {"start_latitude": 42.0, "start_longitude": -111.834}
        self.assertEqual(self.names(self.plan(**north_of_far)), ["Far", "Middle", "Logan"])

    def test_times_use_the_llds_starting_values(self):
        self.visit(self.logan)
        self.visit(self.logan)  # a second machine at the same store
        self.visit(self.middle)
        route = self.plan(start_latitude=41.737, start_longitude=-111.834)  # start at the Logan store

        logan, middle = route["stops"]
        miles = 6.909  # 0.1 degrees of latitude
        drive = round(miles * 1.3 / 45 * 60)  # straight line x 1.3 for roads, at 45 mph
        self.assertEqual((logan["travelMinutes"], logan["arrivalAfterMinutes"]), (0, 0))
        self.assertEqual(logan["minutesOnSite"], 90)  # 45 minutes for each machine
        self.assertEqual(middle["travelMinutes"], drive)
        self.assertEqual(middle["arrivalAfterMinutes"], 90 + drive)
        self.assertEqual(route["totalTravelMinutes"], drive)
        self.assertEqual(route["totalWorkingMinutes"], 135 + drive)
        self.assertEqual(len(logan["visits"]), 2)
        self.assertIsNone(route["warning"])

    def test_without_a_start_the_route_begins_at_the_most_urgent_stop(self):
        self.visit(self.logan)
        self.visit(self.far, status=Machine.OUT_OF_ORDER)
        route = self.plan()
        self.assertEqual(self.names(route)[0], "Far")
        self.assertEqual(route["stops"][0]["travelMinutes"], 0)

    def test_an_optional_stop_that_costs_the_same_either_way_goes_after_the_required_one(self):
        self.visit(self.middle)  # required
        self.visit(self.logan, due_in_days=5, scheduled_in_days=5)  # optional
        self.assertEqual(self.names(self.plan()), ["Middle", "Logan"])

    def test_which_stops_are_required(self):
        self.visit(self.logan, due_in_days=0)  # due on the planned day
        self.visit(self.middle, due_in_days=30, is_shut_down=True)
        self.visit(self.far, due_in_days=30)  # scheduled today, but nothing forces it
        required = {stop["store"]["name"]: stop["isRequired"] for stop in self.plan()["stops"]}
        self.assertEqual(required, {"Logan": True, "Middle": True, "Far": False})

    def test_optional_stops_are_left_out_when_the_day_is_full(self):
        for _ in range(10):  # 10 machines x 45 minutes = 7.5 hours at one required stop
            self.visit(self.logan)
        later = self.visit(self.far, due_in_days=5, scheduled_in_days=5)
        route = self.plan()
        self.assertEqual(self.names(route), ["Logan"])
        self.assertEqual([v["id"] for v in route["visitsLeftOut"]], [later.id])
        self.assertIsNone(route["warning"])

    def test_required_stops_are_kept_past_eight_hours_with_a_warning(self):
        for _ in range(11):  # 8.25 hours
            self.visit(self.logan)
        route = self.plan()
        self.assertEqual(len(route["stops"][0]["visits"]), 11)
        self.assertGreater(route["totalWorkingMinutes"], 480)
        self.assertIn("more than 8 hours", route["warning"])

    def test_default_visits_are_the_callers_open_ones_due_around_that_day(self):
        mine = self.visit(self.logan)
        soon = self.visit(self.middle, due_in_days=6, scheduled_in_days=6)  # inside the 7 day lookahead
        self.visit(self.far, due_in_days=30, scheduled_in_days=30)  # too far out
        overdue = self.visit(self.far, due_in_days=-3, scheduled_in_days=20)  # overdue visits are always planned
        broken = self.visit(self.far, due_in_days=60, scheduled_in_days=60, status=Machine.OUT_OF_ORDER)
        make_visit(make_machine(self.logan), assigned_to=make_staff(self.logan, username="riley"))
        make_visit(make_machine(self.logan), assigned_to=self.repair, completed_at=self.now)

        route = self.plan()
        planned = {v["id"] for stop in route["stops"] for v in stop["visits"]}
        self.assertEqual(planned, {mine.id, soon.id, overdue.id, broken.id})

    def test_chosen_visits_only(self):
        first, second = self.visit(self.logan), self.visit(self.middle)
        route = self.plan(visit_ids=[second.id])
        self.assertEqual(self.names(route), ["Middle"])
        self.assertNotIn(first.id, [v["id"] for stop in route["stops"] for v in stop["visits"]])

    def test_save_moves_the_visits_to_the_planned_day(self):
        tomorrow = self.today + DAY
        moves = self.visit(self.logan, due_in_days=10, scheduled_in_days=5)
        stays = self.visit(self.middle, due_in_days=0, scheduled_in_days=0)  # due today: tomorrow is past its deadline

        self.plan(date=tomorrow)  # planning alone changes nothing
        moves.refresh_from_db()
        self.assertEqual(moves.scheduled_date, self.today + 5 * DAY)

        route = self.plan(date=tomorrow, save=True)
        self.assertTrue(route["saved"])
        moves.refresh_from_db()
        stays.refresh_from_db()
        self.assertEqual(moves.scheduled_date, tomorrow)
        self.assertEqual(stays.scheduled_date, self.today)

    def test_start_location_errors(self):
        self.visit(self.logan)
        for start in (
            {"start_latitude": 41.7},
            {"start_longitude": -111.8},
            {"start_latitude": 95, "start_longitude": 0},
        ):
            with self.assertRaises(InvalidInput) as ctx:
                self.plan(**start)
            self.assertEqual(ctx.exception.code, "start_invalid")

    def test_visit_errors(self):
        self.visit(self.logan)
        someone_elses = make_visit(make_machine(self.logan), assigned_to=make_staff(self.logan, username="riley"))
        done = make_visit(make_machine(self.logan), assigned_to=self.repair, completed_at=self.now)
        for visit_id in (uuid4(), someone_elses.id):
            with self.assertRaises(NotFound) as ctx:
                self.plan(visit_ids=[visit_id])
            self.assertEqual(ctx.exception.code, "visit_not_found")
        with self.assertRaises(Conflict) as ctx:
            self.plan(visit_ids=[done.id])
        self.assertEqual(ctx.exception.code, "visit_closed")

    def test_no_visits_and_a_day_in_the_past(self):
        with self.assertRaises(InvalidInput) as ctx:
            self.plan()
        self.assertEqual(ctx.exception.code, "no_visits")
        self.visit(self.logan)
        with self.assertRaises(InvalidInput) as ctx:
            self.plan(date=self.today - DAY)
        self.assertEqual(ctx.exception.code, "date_in_past")

    def test_only_repair_staff_can_plan(self):
        manager = make_staff(self.logan, username="boss", role=roles.MANAGER)
        boss_of_all = make_user(self.logan, username="super", role=roles.SUPER_ADMIN)
        for caller in (manager, boss_of_all, None):
            with self.assertRaises(NotPermitted):
                services.plan_repair_route(caller, self.today)

    def test_api(self):
        visit = self.visit(self.logan)
        client = APIClient()
        client.force_authenticate(self.repair)
        body = {"date": self.today.isoformat(), "startLatitude": 41.7, "startLongitude": -111.834}
        res = client.post("/api/v1/maintenance/repair-route/", body, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["stops"][0]["visits"][0]["id"], visit.id)
        self.assertFalse(res.data["saved"])

        res = client.post("/api/v1/maintenance/repair-route/", {"date": self.today.isoformat(), "startLatitude": 41.7})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "start_invalid")


class TwoOptTests(TestCase):
    def test_two_opt_removes_a_crossing(self):
        class Stop:
            def __init__(self, lat, lng):
                self.point = (lat, lng)

        # Four corners of a square, visited in a crossing order.
        a, b, c, d = Stop(0.0, 0.0), Stop(0.0, 1.0), Stop(1.0, 1.0), Stop(1.0, 0.0)
        crossing = [a, c, b, d]
        better = routing.two_opt(None, crossing)
        self.assertLess(routing.route_travel_minutes(None, better), routing.route_travel_minutes(None, crossing))


class PlanRepairRoutePerformanceTests(TestCase):
    """Requirements: plan the route for up to 50 scheduled repair stops within 3 seconds.

    Shared CI runners (GitLab sets CI=true) are several times slower, so CI checks a looser limit.
    """

    LIMIT_SECONDS = 12.0 if os.environ.get("CI") else 3.0

    def test_fifty_stops_in_under_three_seconds(self):
        home = make_store("Home", hours=None)
        repair = make_user(home, username="repair", role=roles.REPAIR_STAFF)
        now = timezone.now()
        today = store_today(home)
        for n in range(50):  # a scattered grid of stores, one due machine at each
            lat, lng = 41.0 + (n * 7 % 10) * 0.05, -112.0 + (n * 3 % 10) * 0.05 + n * 0.001
            store = make_store(f"Store {n}", hours=None, lat=f"{lat:.6f}", lng=f"{lng:.6f}")
            machine = make_machine(store, service_due_by=now)
            make_visit(machine, assigned_to=repair, scheduled_date=today)

        started = time.perf_counter()
        route = services.plan_repair_route(repair, today, start_latitude=41.0, start_longitude=-112.0)
        elapsed = time.perf_counter() - started

        self.assertEqual(len(route["stops"]), 50)
        self.assertLess(elapsed, self.LIMIT_SECONDS, f"Planning 50 stops took {elapsed:.2f} s")
