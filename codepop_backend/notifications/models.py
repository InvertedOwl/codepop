# Sprint 2 (Dev F): `notification`, `notificationIngredient`, `pushDevice` from the LLD's
# "Support and Notifications" and "Accounts and Locations" tables. `notification` has foreign keys
# to `machine`, so its migration waits for the `maintenance` app's first `machine` migration.
