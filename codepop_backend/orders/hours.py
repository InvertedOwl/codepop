"""When a store is open (LLD CreateOrder step 1).

A store is open at a time when that time, in the store's time zone, falls between
openTime and closeTime of that day's storeHours row, or of the previous day's row
when that row closes after midnight. A day with no row is closed.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def _hours_by_day(store):
    return {h.day_of_week: h for h in store.hours.all()}


def is_open_at(store, at: datetime, hours=None) -> bool:
    hours = hours or _hours_by_day(store)
    local = at.astimezone(ZoneInfo(store.time_zone))
    t = local.time()
    today = hours.get(local.weekday())
    if today:
        if today.open_time < today.close_time:
            if today.open_time <= t < today.close_time:
                return True
        elif t >= today.open_time:  # closes after midnight; this is the evening part
            return True
    yesterday = hours.get((local.weekday() - 1) % 7)
    return bool(yesterday and yesterday.close_time < yesterday.open_time and t < yesterday.close_time)


def is_open_between(store, start: datetime, end: datetime) -> bool:
    """Open for the whole span (checked at both ends and every 15 minutes between)."""
    hours = _hours_by_day(store)
    t = start
    while t < end:
        if not is_open_at(store, t, hours):
            return False
        t += timedelta(minutes=15)
    return is_open_at(store, end, hours)


def next_opening(store, after: datetime) -> datetime | None:
    """The next time the store opens after `after` (None if it never opens)."""
    hours = _hours_by_day(store)
    tz = ZoneInfo(store.time_zone)
    local = after.astimezone(tz)
    for offset in range(8):
        day = local.date() + timedelta(days=offset)
        row = hours.get(day.weekday())
        if row:
            opens = datetime.combine(day, row.open_time, tzinfo=tz)
            if opens > after:
                return opens
    return None
