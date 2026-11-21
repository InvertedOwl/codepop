"""Route math for PlanRepairRoute (LLD > Machine Maintenance Module > PlanRepairRoute). Owned by Dev E.

Plain functions with no database access, so they are easy to test and to swap for a maps API later.
A "point" is a (latitude, longitude) pair. A route is a list of stops, and each stop has a `point`.
"""

from functools import lru_cache

from common.geo import haversine_miles

# Starting values from the LLD, to be tuned.
ROAD_FACTOR = 1.3  # roads are longer than a straight line
SPEED_MPH = 45
MINUTES_PER_MACHINE = 45
WORKDAY_MINUTES = 8 * 60


@lru_cache(maxsize=4096)  # planning a route asks for the same pairs of stops many times
def travel_minutes(a, b) -> float:
    """Estimated driving time between two points."""
    miles = haversine_miles(a[0], a[1], b[0], b[1]) * ROAD_FACTOR
    return miles / SPEED_MPH * 60


def route_travel_minutes(start, route) -> float:
    """Total driving time for the route, from `start` (or from the first stop when there is no start)."""
    points = ([start] if start else []) + [stop.point for stop in route]
    return sum(travel_minutes(a, b) for a, b in zip(points, points[1:], strict=False))


def nearest_neighbor(start, stops) -> list:
    """Order the stops by always driving to the closest one left. Without a start, begins at stops[0]."""
    left = list(stops)
    if not left:
        return []
    route = []
    here = start
    if here is None:
        route.append(left.pop(0))
        here = route[0].point
    while left:
        closest = min(left, key=lambda stop: travel_minutes(here, stop.point))
        left.remove(closest)
        route.append(closest)
        here = closest.point
    return route


def two_opt(start, route) -> list:
    """Improve the order by reversing stretches of the route while that shortens the total drive."""
    best = list(route)
    best_minutes = route_travel_minutes(start, best)
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                minutes = route_travel_minutes(start, candidate)
                if minutes < best_minutes - 1e-9:
                    best, best_minutes, improved = candidate, minutes, True
    return best


def cheapest_insertion(start, route, stop) -> list:
    """The route with `stop` added where it adds the least driving. On a tie it goes later in the day."""
    options = [route[:i] + [stop] + route[i:] for i in range(len(route) + 1)]
    return min(reversed(options), key=lambda option: round(route_travel_minutes(start, option), 6))


def working_minutes(start, route) -> float:
    """Driving time plus time on site for the whole route."""
    return route_travel_minutes(start, route) + sum(stop.minutes_on_site for stop in route)
