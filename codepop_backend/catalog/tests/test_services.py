"""Inventory service: UpdateInventory, CreateShipment, UpdateShipmentStatus, RequestSupplies,
and ratings in GetMenu. One test per LLD error, a happy path, and the roles that are refused."""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.test import TestCase

from catalog.models import Ingredient, Inventory, InventoryUsage, Shipment
from catalog.services import (
    apply_inventory_change,
    create_shipment,
    get_menu,
    record_inventory_change,
    request_supplies,
    store_today,
    update_inventory,
    update_shipment_status,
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
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.testing import make_ingredient, make_store, make_user, make_world
from notifications import services as notifications
from users import roles

UNKNOWN_ID = "00000000-0000-4000-8000-000000000999"
# Boise, ID: in another region, about 230 miles from Logan (LLD UC-30: a hub in another region may be used).
BOISE = ("43.615000", "-116.202300")


class InventoryTestCase(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        self.i = self.world.ingredients
        self.hub = make_hub(self.world.region)
        self.manager = make_staff(self.store, "mgr", roles.MANAGER)
        self.admin = make_staff(self.store, "adm", roles.ADMIN)
        self.repair = make_staff(self.store, "fixit", roles.REPAIR_STAFF)
        self.logistics = make_logistics(self.store, self.world.region)
        self.root = make_super_admin(self.store)
        self.customer = make_user(self.store, "alice")
        self.other_store = make_store("Logan North", self.world.region)
        self.other_manager = make_staff(self.other_store, "mgr2", roles.MANAGER)
        self.tomorrow = store_today(self.store) + timedelta(days=1)
        self.yesterday = store_today(self.store) - timedelta(days=1)

    def assertCode(self, exc_class, code, fn, *args, **kwargs):  # noqa: N802 - unittest naming
        with self.assertRaises(exc_class) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)
        return ctx.exception

    def quantity(self, ingredient, *, hub=None):
        location = {"supply_hub": hub} if hub else {"store": self.store}
        inv = Inventory.objects.filter(ingredient=ingredient, **location).first()
        return inv.quantity if inv else None


# ---------------------------------------------------------------------------
# UpdateInventory
# ---------------------------------------------------------------------------
class UpdateInventoryTests(InventoryTestCase):
    def change(self, caller, **kwargs):
        args = {
            "store_id": self.store.id,
            "ingredient_id": self.i["coke"].id,
            "change_amount": "10",
            "reason": "restock",
        }
        args.update(kwargs)
        return update_inventory(caller, **args)

    def test_manager_restocks(self):
        result = self.change(self.manager)
        self.assertEqual(result["quantity"], Decimal("110"))
        self.assertEqual((result["thresholdLevel"], result["isLow"]), (Decimal("5"), False))
        self.assertEqual(self.quantity(self.i["coke"]), Decimal("110"))

    def test_admin_and_super_admin_may_change_stock(self):
        self.change(self.admin, reason="waste", change_amount="-1")
        self.change(self.root, reason="correction", change_amount="-1")
        self.assertEqual(self.quantity(self.i["coke"]), Decimal("98"))

    def test_restock_creates_the_row_with_the_ingredients_threshold(self):
        mint = make_ingredient("Mint", "add_in")
        result = self.change(self.manager, ingredient_id=mint.id, change_amount="12")
        self.assertEqual((result["quantity"], result["thresholdLevel"]), (Decimal("12"), mint.threshold_level))

    def test_waste_and_correction_are_audited(self):
        with mock.patch("common.events.audit") as audit:
            self.change(self.manager, reason="waste", change_amount="-3")
            self.change(self.manager, reason="correction", change_amount="2")
            self.change(self.manager, reason="restock", change_amount="2")
        self.assertEqual([c.args[1] for c in audit.call_args_list], ["inventory waste", "inventory correction"])

    def test_correction_may_go_either_way_but_never_zero(self):
        self.change(self.manager, reason="correction", change_amount="-100.5")
        self.assertEqual(self.quantity(self.i["coke"]), Decimal("-0.50"))  # stored as is, flagged as low
        self.assertCode(
            InvalidInput, "change_amount_invalid", self.change, self.manager, reason="correction", change_amount="0"
        )

    # --- errors -----------------------------------------------------------------------------
    def test_invalid_reason(self):
        self.assertCode(InvalidInput, "reason_invalid", self.change, self.manager, reason="stolen")

    def test_order_and_shipment_reasons_are_not_for_staff(self):
        for reason in ("order", "shipment_in", "shipment_out"):
            self.assertCode(NotPermitted, "not_permitted", self.change, self.manager, reason=reason)

    def test_wrong_sign_or_zero(self):
        self.assertCode(InvalidInput, "change_amount_invalid", self.change, self.manager, change_amount="-5")
        self.assertCode(
            InvalidInput, "change_amount_invalid", self.change, self.manager, reason="waste", change_amount="5"
        )
        self.assertCode(InvalidInput, "change_amount_invalid", self.change, self.manager, change_amount="0")
        self.assertCode(InvalidInput, "change_amount_invalid", self.change, self.manager, change_amount="1.005")

    def test_store_missing_or_not_found(self):
        self.assertCode(InvalidInput, "store_required", self.change, self.manager, store_id=None)
        self.assertCode(NotFound, "store_not_found", self.change, self.manager, store_id=UNKNOWN_ID)

    def test_ingredient_not_found(self):
        self.assertCode(NotFound, "ingredient_not_found", self.change, self.manager, ingredient_id=UNKNOWN_ID)

    def test_inventory_row_not_found_except_for_restock(self):
        mint = make_ingredient("Mint", "add_in")
        self.assertCode(
            NotFound,
            "inventory_not_found",
            self.change,
            self.manager,
            ingredient_id=mint.id,
            reason="waste",
            change_amount="-1",
        )

    def test_refused_roles(self):
        for caller in (None, self.customer, self.repair, self.logistics, self.other_manager):
            self.assertCode(NotPermitted, "not_permitted", self.change, caller)
        self.assertEqual(self.quantity(self.i["coke"]), Decimal("100"))

    # --- the internal path used by orders and shipments --------------------------------------
    def test_order_usage_needs_the_order(self):
        self.assertCode(
            InvalidInput,
            "order_required",
            apply_inventory_change,
            None,
            store_id=self.store.id,
            ingredient_id=self.i["coke"].id,
            change_amount="-1",
            reason="order",
        )

    def test_shipment_reasons_need_a_real_shipment_that_carries_the_item(self):
        args = {"ingredient_id": self.i["coke"].id, "change_amount": "5", "reason": "shipment_in"}
        self.assertCode(InvalidInput, "shipment_required", apply_inventory_change, None, **args)
        self.assertCode(NotFound, "shipment_not_found", apply_inventory_change, None, shipment_id=UNKNOWN_ID, **args)
        shipment = make_shipment(self.store, [(self.i["sprite"], 5)], hub=self.hub)
        self.assertCode(
            InvalidInput, "ingredient_not_on_shipment", apply_inventory_change, None, shipment_id=shipment.id, **args
        )

    def test_shipment_out_needs_a_hub(self):
        shipment = make_shipment(self.store, [(self.i["coke"], 5)], supplier="Bob's Syrups")
        self.assertCode(
            InvalidInput,
            "shipment_out_local_supplier",
            apply_inventory_change,
            None,
            shipment_id=shipment.id,
            ingredient_id=self.i["coke"].id,
            change_amount="-5",
            reason="shipment_out",
        )

    # --- low stock notifications (step 5) -----------------------------------------------------
    def test_low_stock_and_out_of_stock_tell_the_stores_managers_and_admins(self):
        with mock.patch("notifications.services.notify") as notify:
            self.change(self.manager, reason="waste", change_amount="-95")  # 100 -> 5: at the threshold
            self.change(self.manager, reason="waste", change_amount="-2")  # 5 -> 3: already low, no repeat
            self.change(self.manager, reason="waste", change_amount="-3")  # 3 -> 0: out of stock
            self.change(self.manager, reason="waste", change_amount="-1")  # 0 -> -1: already out
        self.assertEqual(notify.call_count, 2)
        low, out = notify.call_args_list
        self.assertEqual(set(low.args[0]), {self.manager, self.admin})
        self.assertEqual(low.args[1], notifications.LOW_STOCK)
        self.assertIn("running low", low.args[2])
        self.assertEqual(low.kwargs["ingredients"], [self.i["coke"]])
        self.assertIn("out of stock", out.args[2])

    def test_order_usage_raises_the_same_alert(self):
        inv = Inventory.objects.get(store=self.store, ingredient=self.i["coke"])
        with mock.patch("notifications.services.notify") as notify:
            record_inventory_change(inv, Decimal("-96"), "waste")  # the shared path orders use
        notify.assert_called_once()

    def test_hub_stock_raises_no_store_alert(self):
        inv = hub_stock(self.hub, self.i["coke"], 10)
        with mock.patch("notifications.services.notify") as notify:
            record_inventory_change(inv, Decimal("-10"), "waste")
        notify.assert_not_called()


# ---------------------------------------------------------------------------
# CreateShipment
# ---------------------------------------------------------------------------
class CreateShipmentTests(InventoryTestCase):
    def setUp(self):
        super().setUp()
        hub_stock(self.hub, self.i["coke"], 100)
        hub_stock(self.hub, self.i["vanilla"], 40)

    def ship(self, caller, **kwargs):
        args = {
            "store_id": self.store.id,
            "scheduled_date": self.tomorrow,
            "items": [(self.i["coke"].id, "20")],
            "supply_hub_id": self.hub.id,
        }
        args.update(kwargs)
        return create_shipment(caller, **args)

    def test_logistics_manager_plans_a_hub_shipment(self):
        with mock.patch("common.events.audit") as audit:
            result = self.ship(self.logistics, items=[(self.i["coke"].id, "20"), (self.i["vanilla"].id, "4.5")])
        self.assertEqual(
            (result["status"], result["supplyHubId"], result["storeId"]), ("planned", self.hub.id, self.store.id)
        )
        self.assertEqual(
            [(i["name"], i["quantity"]) for i in result["items"]],
            [("Coke", Decimal("20")), ("Vanilla", Decimal("4.5"))],
        )
        self.assertLess(result["distanceMiles"], 5)
        self.assertEqual(self.quantity(self.i["coke"], hub=self.hub), Decimal("100"))  # planned moves no stock
        audit.assert_called_once()
        self.assertEqual(audit.call_args.args[1], "shipment created")

    def test_local_supplier_shipment(self):
        result = self.ship(self.root, supply_hub_id=None, local_supplier_name="  Bob's Syrups ")
        self.assertEqual((result["supplyHubId"], result["localSupplierName"]), (None, "Bob's Syrups"))
        self.assertNotIn("distanceMiles", result)

    def test_hub_in_another_region_within_the_limit(self):
        boise = make_hub(make_region("G"), "Boise Supply Hub", BOISE)
        hub_stock(boise, self.i["coke"], 50)
        result = self.ship(self.logistics, supply_hub_id=boise.id)
        self.assertGreater(result["distanceMiles"], 200)

    def test_available_stock_counts_other_planned_shipments(self):
        make_shipment(self.other_store, [(self.i["coke"], 90)], hub=self.hub)
        error = self.assertCode(InvalidInput, "hub_stock_short", self.ship, self.logistics)
        self.assertEqual(error.details["shortItems"][0]["available"], Decimal("10"))
        self.assertEqual(Shipment.objects.count(), 1)

    def test_scheduled_shipment_is_created_short_and_tells_logistics(self):
        with mock.patch("notifications.services.notify") as notify:
            result = self.ship(None, scheduled=True, items=[(self.i["coke"].id, "150")])
        self.assertEqual(result["shortItems"][0]["available"], Decimal("100"))
        self.assertEqual(notify.call_args.args[0], [self.logistics])
        self.assertEqual(notify.call_args.args[1], notifications.OTHER)
        self.assertCode(NotPermitted, "not_permitted", self.ship, self.logistics, scheduled=True)

    # --- errors -----------------------------------------------------------------------------
    def test_store_not_found(self):
        self.assertCode(NotFound, "store_not_found", self.ship, self.logistics, store_id=UNKNOWN_ID)

    def test_hub_or_supplier_but_not_both_or_neither(self):
        self.assertCode(InvalidInput, "source_invalid", self.ship, self.logistics, local_supplier_name="Bob's")
        self.assertCode(InvalidInput, "source_invalid", self.ship, self.logistics, supply_hub_id=None)
        self.assertCode(
            InvalidInput, "source_invalid", self.ship, self.logistics, supply_hub_id=None, local_supplier_name="  "
        )

    def test_hub_not_found(self):
        self.assertCode(NotFound, "hub_not_found", self.ship, self.logistics, supply_hub_id=UNKNOWN_ID)

    def test_hub_more_than_1000_miles_away(self):
        new_york = make_hub(make_region("B"), "New York Supply Hub", NEW_YORK)
        self.assertCode(InvalidInput, "hub_too_far", self.ship, self.logistics, supply_hub_id=new_york.id)

    def test_scheduled_date_in_the_past(self):
        self.assertCode(InvalidInput, "date_in_past", self.ship, self.logistics, scheduled_date=self.yesterday)
        self.ship(self.logistics, scheduled_date=store_today(self.store))  # today is fine

    def test_bad_items(self):
        coke = self.i["coke"].id
        self.assertCode(InvalidInput, "no_items", self.ship, self.logistics, items=[])
        self.assertCode(InvalidInput, "duplicate_ingredient", self.ship, self.logistics, items=[(coke, 1), (coke, 2)])
        self.assertCode(InvalidInput, "quantity_invalid", self.ship, self.logistics, items=[(coke, 0)])
        self.assertCode(InvalidInput, "quantity_invalid", self.ship, self.logistics, items=[(coke, "-1")])
        self.assertCode(NotFound, "ingredient_not_found", self.ship, self.logistics, items=[(UNKNOWN_ID, 1)])

    def test_refused_roles(self):
        other_logistics = make_logistics(self.store, make_region("A"), "logistics.a")
        for caller in (None, self.customer, self.manager, self.admin, other_logistics):
            self.assertCode(NotPermitted, "not_permitted", self.ship, caller)
        self.assertFalse(Shipment.objects.exists())


# ---------------------------------------------------------------------------
# UpdateShipmentStatus
# ---------------------------------------------------------------------------
class UpdateShipmentStatusTests(InventoryTestCase):
    def setUp(self):
        super().setUp()
        hub_stock(self.hub, self.i["coke"], 100)
        hub_stock(self.hub, self.i["vanilla"], 40)
        self.shipment = make_shipment(self.store, [(self.i["coke"], 20), (self.i["vanilla"], 4)], hub=self.hub)

    def test_full_trip_moves_stock_from_the_hub_to_the_store(self):
        with mock.patch("notifications.services.notify") as notify:
            sent = update_shipment_status(self.logistics, self.shipment.id, "in_transit")
        self.assertEqual(sent["status"], "in_transit")
        self.assertEqual(self.quantity(self.i["coke"], hub=self.hub), Decimal("80"))
        self.assertEqual(self.quantity(self.i["vanilla"], hub=self.hub), Decimal("36"))
        self.assertEqual(self.quantity(self.i["coke"]), Decimal("100"))  # not at the store yet
        self.assertEqual(set(notify.call_args.args[0]), {self.manager, self.admin})
        self.assertIn("Confirm it when it arrives", notify.call_args.args[2])

        delivered = update_shipment_status(self.manager, self.shipment.id, "delivered")
        self.assertEqual(delivered["status"], "delivered")
        self.assertIsNotNone(delivered["deliveredAt"])
        self.assertEqual(self.quantity(self.i["coke"]), Decimal("120"))
        reasons = InventoryUsage.objects.filter(shipment=self.shipment).values_list("reason", flat=True)
        self.assertEqual(sorted(reasons), ["shipment_in", "shipment_in", "shipment_out", "shipment_out"])

    def test_delivery_creates_the_stores_row_for_a_new_item(self):
        mint = make_ingredient("Mint", "add_in")
        shipment = make_shipment(self.store, [(mint, 8)], supplier="Bob's Syrups", status="in_transit")
        update_shipment_status(self.admin, shipment.id, "delivered")
        self.assertEqual(self.quantity(mint), Decimal("8"))

    def test_local_supplier_in_transit_moves_no_hub_stock(self):
        shipment = make_shipment(self.store, [(self.i["coke"], 5)], supplier="Bob's Syrups")
        update_shipment_status(self.logistics, shipment.id, "in_transit")
        self.assertFalse(InventoryUsage.objects.filter(shipment=shipment).exists())

    def test_cancel_moves_no_stock(self):
        update_shipment_status(self.root, self.shipment.id, "canceled")
        self.assertEqual(self.quantity(self.i["coke"], hub=self.hub), Decimal("100"))

    def test_logistics_for_the_hubs_region_may_send_it(self):
        boise = make_hub(make_region("G"), "Boise Supply Hub", BOISE)
        hub_stock(boise, self.i["coke"], 50)
        boise_logistics = make_logistics(self.store, boise.region, "logistics.g")
        shipment = make_shipment(self.store, [(self.i["coke"], 5)], hub=boise)
        update_shipment_status(boise_logistics, shipment.id, "in_transit")
        self.assertEqual(self.quantity(self.i["coke"], hub=boise), Decimal("45"))

    def test_failed_stock_change_rolls_everything_back(self):
        mint = make_ingredient("Mint", "add_in")  # the hub has no Mint row
        shipment = make_shipment(self.store, [(self.i["coke"], 5), (mint, 5)], hub=self.hub)
        self.assertCode(
            NotFound, "inventory_not_found", update_shipment_status, self.logistics, shipment.id, "in_transit"
        )
        shipment.refresh_from_db()
        self.assertEqual(shipment.status, "planned")
        self.assertEqual(self.quantity(self.i["coke"], hub=self.hub), Decimal("100"))
        self.assertFalse(InventoryUsage.objects.filter(shipment=shipment).exists())

    # --- errors -----------------------------------------------------------------------------
    def test_invalid_status(self):
        self.assertCode(
            InvalidInput, "status_invalid", update_shipment_status, self.logistics, self.shipment.id, "planned"
        )

    def test_shipment_not_found_or_out_of_scope(self):
        self.assertCode(
            NotFound, "shipment_not_found", update_shipment_status, self.logistics, UNKNOWN_ID, "in_transit"
        )
        other_logistics = make_logistics(self.store, make_region("A"), "logistics.a")
        for caller in (None, self.customer, self.repair, self.other_manager, other_logistics):
            self.assertCode(
                NotFound, "shipment_not_found", update_shipment_status, caller, self.shipment.id, "canceled"
            )

    def test_change_not_allowed_from_the_current_status(self):
        self.assertCode(
            Conflict, "status_change_not_allowed", update_shipment_status, self.root, self.shipment.id, "delivered"
        )
        update_shipment_status(self.root, self.shipment.id, "canceled")
        self.assertCode(
            Conflict, "status_change_not_allowed", update_shipment_status, self.root, self.shipment.id, "in_transit"
        )

    def test_shipment_without_items(self):
        empty = make_shipment(self.store, [], hub=self.hub)
        self.assertCode(InvalidInput, "no_items", update_shipment_status, self.logistics, empty.id, "in_transit")
        update_shipment_status(self.logistics, empty.id, "canceled")  # an empty shipment can still be canceled

    def test_each_status_has_its_own_people(self):
        self.assertCode(
            NotPermitted, "not_permitted", update_shipment_status, self.manager, self.shipment.id, "in_transit"
        )
        update_shipment_status(self.logistics, self.shipment.id, "in_transit")
        self.assertCode(
            NotPermitted, "not_permitted", update_shipment_status, self.logistics, self.shipment.id, "delivered"
        )


# ---------------------------------------------------------------------------
# RequestSupplies
# ---------------------------------------------------------------------------
class RequestSuppliesTests(InventoryTestCase):
    def request(self, caller, **kwargs):
        args = {
            "store_id": self.store.id,
            "items": [(self.i["coke"].id, "30")],
            "needed_by": self.tomorrow,
            "notes": "Big game Friday",
        }
        args.update(kwargs)
        return request_supplies(caller, **args)

    def test_manager_asks_the_regions_logistics_managers(self):
        with mock.patch("common.events.audit") as audit, mock.patch("notifications.services.notify") as notify:
            result = self.request(self.manager)
        self.assertEqual((result["logisticsManagersNotified"], result["superAdminsNotified"]), (1, 0))
        self.assertEqual([(i["name"], i["quantity"]) for i in result["items"]], [("Coke", Decimal("30"))])
        self.assertEqual(audit.call_args.args[1], "supply request created")
        self.assertEqual(result["requestId"], audit.return_value.id)  # the request id is the audit entry's id
        self.assertEqual(notify.call_args.args[0], [self.logistics])
        self.assertIn("Big game Friday", notify.call_args.args[2])
        self.assertEqual(self.quantity(self.i["coke"]), Decimal("100"))  # nothing reserved or moved

    def test_goes_to_super_admins_when_the_region_has_no_logistics_manager(self):
        self.logistics.role = roles.ACCOUNT_USER
        self.logistics.region = None
        self.logistics.save()
        with mock.patch("notifications.services.notify") as notify:
            result = self.request(self.manager, needed_by=None, notes=None)
        self.assertEqual((result["logisticsManagersNotified"], result["superAdminsNotified"]), (0, 1))
        self.assertEqual(notify.call_args.args[0], [self.root])

    # --- errors -----------------------------------------------------------------------------
    def test_store_not_found(self):
        self.assertCode(NotFound, "store_not_found", self.request, self.manager, store_id=UNKNOWN_ID)

    def test_ingredient_not_found_or_inactive(self):
        Ingredient.objects.filter(id=self.i["lime"].id).update(is_active=False)
        self.assertCode(NotFound, "ingredient_not_found", self.request, self.manager, items=[(self.i["lime"].id, 1)])

    def test_no_items_or_too_many(self):
        self.assertCode(InvalidInput, "no_items", self.request, self.manager, items=[])
        many = [(make_ingredient(f"Add-in {n}", "add_in").id, 1) for n in range(51)]
        self.assertCode(InvalidInput, "too_many_items", self.request, self.manager, items=many)

    def test_duplicate_or_zero_quantity(self):
        coke = self.i["coke"].id
        self.assertCode(InvalidInput, "duplicate_ingredient", self.request, self.manager, items=[(coke, 1), (coke, 1)])
        self.assertCode(InvalidInput, "quantity_invalid", self.request, self.manager, items=[(coke, 0)])

    def test_needed_by_in_the_past(self):
        self.assertCode(InvalidInput, "date_in_past", self.request, self.manager, needed_by=self.yesterday)

    def test_notes_too_long(self):
        self.assertCode(InvalidInput, "notes_too_long", self.request, self.manager, notes="x" * 501)
        self.request(self.manager, notes="x" * 500)

    def test_only_the_stores_managers(self):
        for caller in (None, self.customer, self.admin, self.logistics, self.root, self.other_manager):
            self.assertCode(NotPermitted, "not_permitted", self.request, caller)


# ---------------------------------------------------------------------------
# GetMenu ratings (step 4)
# ---------------------------------------------------------------------------
class MenuRatingTests(TestCase):
    def test_menu_shows_each_drinks_rating_summary(self):
        world = make_world()
        dirty_coke = world.drinks["dirty_coke"]
        ratings = {dirty_coke.id: {"averageRating": Decimal("4.50"), "ratingCount": 2, "userRating": None}}
        with mock.patch("catalog.services.get_ratings_for", return_value=ratings) as get_ratings:
            menu = {d["name"]: d for d in get_menu(world.store.id)}
        self.assertEqual(set(get_ratings.call_args.kwargs["drink_ids"]), {d.id for d in world.drinks.values()})
        self.assertEqual((menu["Dirty Coke"]["averageRating"], menu["Dirty Coke"]["ratingCount"]), (Decimal("4.50"), 2))
        self.assertEqual((menu["Cherry Sprite"]["averageRating"], menu["Cherry Sprite"]["ratingCount"]), (None, 0))
