"""Order timing settings. Placeholders until stores report real preparation times (LLD GetNearbyStores step 3)."""

from datetime import timedelta

PREP_TIME_BASE = timedelta(minutes=3)  # machine warm-up + cup + ice
PREP_TIME_PER_DRINK = timedelta(minutes=1)
PICKUP_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I
PICKUP_CODE_LENGTH = 6
QR_CODE_VALID_FOR = timedelta(days=1)  # after the order's ready time
MIN_CARD_PAYMENT = "0.50"  # Stripe's minimum charge in USD
MAX_ITEMS_PER_ORDER = 20


def prep_time(drink_count: int) -> timedelta:
    return PREP_TIME_BASE + PREP_TIME_PER_DRINK * max(drink_count, 1)
