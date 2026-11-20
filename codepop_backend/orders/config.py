"""Order timing settings. Placeholders until stores report real preparation times (LLD GetNearbyStores step 3)."""

from datetime import timedelta

PREP_TIME_BASE = timedelta(minutes=3)  # machine warm-up + cup + ice
PREP_TIME_PER_DRINK = timedelta(minutes=1)
PICKUP_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I
PICKUP_CODE_LENGTH = 6
QR_CODE_VALID_FOR = timedelta(days=1)  # after the order's ready time
MIN_CARD_PAYMENT = "0.50"  # Stripe's minimum charge in USD
MAX_ITEMS_PER_ORDER = 20
# LLD VerifyPickupCode: 5 wrong codes in one minute lock the store's touchscreen for one minute.
PICKUP_CODE_MAX_FAILURES = 5
PICKUP_CODE_LOCKOUT = timedelta(minutes=1)
# LLD ExpireCoolerOrders: the longest an order may wait in a cooler, a store setting that starts at 2 hours
# (still to be confirmed with the customer). A pickup reminder goes out at half of it.
COOLER_MAX_WAIT = timedelta(hours=2)
# LLD AdvanceScheduledOrders: `scheduled` becomes `waiting_to_start` this long before the start time, and an
# order still unpaid this long after its ready time is canceled.
SCHEDULED_ORDER_LEAD = timedelta(minutes=15)
UNPAID_SCHEDULED_ORDER_GRACE = timedelta(minutes=30)
# LLD ReportUserLocation: a geolocation order starts within 500 yards of the store; the app reports at most
# once every 15 seconds per order.
GEOLOCATION_START_MILES = 500 / 1760
LOCATION_REPORT_INTERVAL = timedelta(seconds=15)
# LLD GetRevenueReport / GetStoreExpenses: ranges of at most two years.
REPORT_MAX_DAYS = 731
# LLD GetOrderStats: at most one year; GetStoreOrders: at most 200 orders per page.
STATS_MAX_DAYS = 366
STORE_ORDERS_MAX_LIMIT = 200


def prep_time(drink_count: int) -> timedelta:
    return PREP_TIME_BASE + PREP_TIME_PER_DRINK * max(drink_count, 1)
