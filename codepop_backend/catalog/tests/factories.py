"""Test data for the catalog app's inventory and shipment tests (common/testing.py is frozen)."""

from datetime import timedelta
from decimal import Decimal

from catalog.models import Inventory, Shipment, ShipmentItem
from catalog.services import record_inventory_change, store_today
from common.testing import make_user
from users import roles
from users.models import Region, StaffAssignment, SupplyHub

# Logan, UT: a few miles from make_store()'s default location.
LOGAN = ("41.735500", "-111.834400")
# New York, NY: about 1,970 miles from Logan.
NEW_YORK = ("40.712800", "-74.006000")


def make_hub(region, name="Logan Supply Hub", location=LOGAN):
    hub = SupplyHub(
        name=name,
        region=region,
        address=f"1 Hub Way, {name}",
        time_zone="America/Denver",
        latitude=location[0],
        longitude=location[1],
    )
    hub.save()
    return hub


def make_region(name):
    region = Region(name=name)
    region.save()
    return region


def hub_stock(hub, ingredient, quantity=100):
    inv, _ = Inventory.objects.get_or_create(
        supply_hub=hub, ingredient=ingredient, defaults={"threshold_level": ingredient.threshold_level}
    )
    if quantity:
        record_inventory_change(inv, Decimal(quantity), "restock")
    return inv


def make_staff(store, username, role):
    """A manager, admin, or repair_staff account assigned to `store`."""
    user = make_user(store, username, role=role)
    StaffAssignment(user=user, store=store).save()
    return user


def make_logistics(store, region, username="logistics"):
    return make_user(store, username, role=roles.LOGISTICS_MANAGER, region=region)


def make_super_admin(store, username="root"):
    return make_user(store, username, role=roles.SUPER_ADMIN)


def make_shipment(store, items, *, hub=None, supplier=None, status=Shipment.PLANNED, days_ahead=1):
    """A shipment saved directly (no stock moves). `items` is [(ingredient, quantity)]."""
    shipment = Shipment(
        store=store,
        supply_hub=hub,
        local_supplier_name=supplier if hub is None else None,
        status=status,
        scheduled_date=store_today(store) + timedelta(days=days_ahead),
    )
    shipment.save()
    for ingredient, quantity in items:
        ShipmentItem(shipment=shipment, ingredient=ingredient, quantity=Decimal(quantity)).save()
    return shipment
