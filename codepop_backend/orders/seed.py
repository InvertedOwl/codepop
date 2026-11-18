"""Seed data for the orders app: pickup coolers (step 40). See common/seeding.py for the step
order numbers and what earlier steps leave in `ctx`."""

from common.seeding import get_or_save

from .models import PickupCooler

COOLERS_PER_STORE = 6  # The Requirements "Test Data" section does not give a number.


def seed_coolers(ctx):
    """Empty pickup coolers, numbered from 1, at every store."""
    for store in ctx["stores"].values():
        for number in range(1, COOLERS_PER_STORE + 1):
            get_or_save(PickupCooler, {"store": store, "cooler_number": number})


SEED_STEPS = [(40, seed_coolers)]
