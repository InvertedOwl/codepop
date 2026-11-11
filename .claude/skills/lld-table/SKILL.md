---
name: lld-table
description: Turn a table from LowLevelDesign.md "Database tables" into a CodePop Django model with its constraints, a migration, and constraint tests.
---

# Add an LLD table as a Django model

## 1. Read the spec

In `LowLevelDesign.md` > "Database tables", read the table, the bullet notes under it, and the
"Conventions" section (sync tiers, deterministic IDs, delete rules). Note which module owns it.

## 2. Write the model in the owning app's `models.py`

- Extend `common.models.SyncedModel` unless the LLD says the table is not synced
  (`syncOutbox`, `syncTombstone`, `syncPeerState`).
- `class Meta: db_table = "<exact LLD table name>"`.
- Fields: LLD camelCase → snake_case. `xxxId` foreign keys become `xxx = models.ForeignKey(...)`.
  - Default `on_delete=models.PROTECT`; `CASCADE` / `SET_NULL` only where the LLD says so.
  - A reference to data owned by another node (the LLD says "no database FK"): `models.UUIDField`.
  - Money: `common.money.MoneyField()`; quantities: `DecimalField(max_digits=10, decimal_places=2)`.
  - Enumerations: `CharField(choices=...)` **and** a `CheckConstraint` listing the values.
- Every `CHECK`, `Unique`, and partial unique index → `models.CheckConstraint` / `UniqueConstraint`
  with a descriptive `name`.
- If the LLD lists the table under "Deterministic IDs", set `deterministic_id_fields`.
- Add indexes the "System performance > Database" section lists.

## 3. Migrate

```bash
cd codepop_backend
python manage.py makemigrations <app>
python manage.py migrate
```

Only the app's owner creates migrations in that app. Commit the migration file.

## 4. Test the constraints (`<app>/tests/test_models.py`)

For each CHECK/unique rule, one test that a bad row raises `IntegrityError`
(wrap in `with self.assertRaises(IntegrityError), transaction.atomic():`).

Test factories for the new table go in `<app>/tests/factories.py` (e.g. `make_machine()`).
`common/testing.py` is frozen: use its `make_world()` / `make_user()`, but don't add to it.

## 5. Seed and admin

If the dev data needs rows, add a step to the app's own `<app>/seed.py`:
`SEED_STEPS = [(<order>, seed_something)]`, using `common.seeding.get_or_save` so it is safe to
run twice. The reserved order numbers and what earlier steps leave in `ctx` are listed in
`common/seeding.py`. Don't edit `common/seed_data.py` or the `seed` command.
Register the model in the app's `admin.py` so people can browse it.

## 6. Only your own slice

The merge request should touch only your app's files (see the ownership table in `CLAUDE.md`).
If another app needs to point at your table, it waits for your merge. If you need a change in a
shared file or someone else's contract, ask its owner in a separate merge request.
