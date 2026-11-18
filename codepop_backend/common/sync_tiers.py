"""Which nodes hold each synced table (LLD Conventions > Sync tiers).

The outbox worker (Sprint 2 week 2) uses this to decide which peers get each change.
Keys are LLD table names (`Model._meta.db_table`). A new synced table must be added here;
`common.tests.test_sync` fails for any SyncedModel table that is missing.

    GLOBAL       every node
    STORE_LOCAL  the owning node (usually a store) plus at least two backup peers in its region
    REGIONAL     the supply hub node and the stores in its region
    SHIPMENT     every node in the receiving store's region and, for a hub shipment, the hub's region
    SPLIT        inventory/inventoryUsage: store-local for a store's rows, regional for a hub's rows
"""

GLOBAL = "global"
STORE_LOCAL = "store_local"
REGIONAL = "regional"
SHIPMENT = "shipment"
SPLIT = "split"

TIERS = {
    # Global
    "userTable": GLOBAL,
    "emailConfirmationToken": GLOBAL,
    "revokedToken": GLOBAL,
    "pushDevice": GLOBAL,
    "staffAssignment": GLOBAL,
    "region": GLOBAL,
    "store": GLOBAL,
    "storeHours": GLOBAL,
    "supplyHub": GLOBAL,
    "node": GLOBAL,
    "ingredient": GLOBAL,
    "ingredientFlavorTag": GLOBAL,
    "preference": GLOBAL,
    "drink": GLOBAL,
    "drinkIngredient": GLOBAL,
    "favoriteDrink": GLOBAL,
    "rating": GLOBAL,
    "appeal": GLOBAL,
    # Store-local
    "orderTable": STORE_LOCAL,
    "orderItem": STORE_LOCAL,
    "payment": STORE_LOCAL,
    "refund": STORE_LOCAL,
    "revenue": STORE_LOCAL,
    "storeExpense": STORE_LOCAL,
    "pickupCooler": STORE_LOCAL,
    "qrCode": STORE_LOCAL,
    "machine": STORE_LOCAL,
    "maintenanceSchedule": STORE_LOCAL,
    "machineStatusLog": STORE_LOCAL,
    "supportTicket": STORE_LOCAL,
    "chatMessage": STORE_LOCAL,
    "notification": STORE_LOCAL,
    "notificationIngredient": STORE_LOCAL,
    "auditLog": STORE_LOCAL,
    # Store-local for a store's rows, regional for a supply hub's rows
    "inventory": SPLIT,
    "inventoryUsage": SPLIT,
    # Regional
    "supplyForecast": REGIONAL,
    "supplySchedule": REGIONAL,
    "supplyUsageRecord": REGIONAL,
    "csvImport": REGIONAL,
    # Shipment
    "shipment": SHIPMENT,
    "shipmentItem": SHIPMENT,
}

# Columns that are a local cache, recomputed on each node and never sent (LLD inventory notes).
LOCAL_ONLY_FIELDS = {
    "inventory": {"quantity", "last_updated"},
}


def tier_of(table: str) -> str:
    try:
        return TIERS[table]
    except KeyError as exc:
        raise KeyError(f"{table!r} has no sync tier; add it to common/sync_tiers.py") from exc
