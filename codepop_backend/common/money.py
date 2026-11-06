"""Money helpers. Money is always Decimal with 2 places (LLD: NUMERIC(10, 2)), never float."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import models

CENT = Decimal("0.01")


def to_money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def to_cents(value) -> int:
    return int((to_money(value) * 100).to_integral_value())


def from_cents(cents: int) -> Decimal:
    return to_money(Decimal(cents) / 100)


def MoneyField(**kwargs):  # noqa: N802 - reads like a field class
    """NUMERIC(10, 2) money column."""
    kwargs.setdefault("max_digits", 10)
    kwargs.setdefault("decimal_places", 2)
    return models.DecimalField(**kwargs)
