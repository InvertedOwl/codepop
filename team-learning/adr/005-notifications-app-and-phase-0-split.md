# 005. A notifications app, and splitting the shared files once (Phase 0)

- **Date:** 2026-11-06
- **Status:** proposed (Phase 0, CodePop Sprint 2–3 Work Plan)

## Context
Sprint 2 has six people working in parallel, each owning a slice. Two things would make them
edit the same files or depend on each other in a loop:

1. The LLD lists `notification`, `notificationIngredient` and `pushDevice` under User
   Management. `notification` has foreign keys to `machine`, `inventory`, `orderTable` and
   `qrCode`. In the `users` app, the base app every other app depends on, that would make
   `users` depend on `maintenance`, `catalog` and `orders` as well.
2. Several files were shared by everyone: the root `urls.py`, the one `seed` command, the
   Celery schedule, `openapi.yaml`, `common/testing.py`, and the event hooks.

## Decision
- Add a `notifications` app (Dev F) for those three tables and the LLD notification functions.
  Table names, columns and function names stay exactly as in the LLD; only the code moves.
- Staff alerts call `notifications.services.notify(recipients, type, message, ...)`. The caller
  chooses recipients with `users.scope.managers_for/admins_for/repair_staff_for`, as each LLD
  function states. Repeat checks use `recently_notified(...)` and `already_reported_ingredients(...)`.
- Split the shared files once (Phase 0):
  - the root `urls.py` mounts every app's `urls.py`;
  - `manage.py seed` runs each app's `seed.py` `SEED_STEPS` in reserved order (`common/seeding.py`);
  - each app declares periodic jobs in its own `tasks.py` `PERIODIC_TASKS` (`common/scheduling.py`);
  - every cross-slice contract exists as a stub with its final signature (see `CLAUDE.md`).

## Consequences
- After Phase 0, a normal merge request only touches files in its owner's slice.
- A contract change is its own merge request that changes only the stub and its tests.
- `notifications` migrations depend on `maintenance` (for `machine`), so Dev F's table merge waits
  for Dev E's first `machine` migration.
