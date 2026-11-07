---
name: lld-function
description: Implement one Low Level Design function (e.g. "VerifyPickupCode", "GetRevenueReport") end to end in the CodePop backend — service, API endpoint, and tests — following the project's conventions.
---

# Implement an LLD function

Use this when asked to build a function named in `LowLevelDesign.md` > "Module functions".

## 1. Read the spec

- Find `###### <FunctionName>` in `LowLevelDesign.md`. Read its Parameters, Permissions,
  Behavior, Returns, and Errors rows, plus the module's intro paragraph (it defines terms
  like "known stores" or the order status table).
- Read the tables it touches under "Database tables". If a table doesn't exist yet, stop and
  build it first (see the `lld-table` skill).
- Read `CLAUDE.md` for conventions.

## 2. Find the home

The module decides the app: User Management → `users` (except the notification and push-device
functions, which go in `notifications`, ADR 005), Order Management → `orders`,
Soda Catalog → `catalog`, AI Recommendation → `ai_recommendation`, AI Chatbot → `chatbot`,
Machine Maintenance → `maintenance`, Supply Forecasting → `forecasting`.
Look at an existing function in the same app's `services.py` and copy its shape.
Good references: `orders/services.py::create_order`, `catalog/services.py::create_custom_drink`.

## 3. Write the service (`<app>/services.py`)

- Name: snake_case of the LLD name (`VerifyPickupCode` → `verify_pickup_code`).
- First argument is `caller` (a `User`, or `None` for a guest). Docstring starts with `LLD <Name>`.
- Check permissions from `caller.role` and `users.scope.is_staff_for_store()` — never from request data.
  Use `users.roles` sets (`ORDER_STAFF_ROLES`, `ANALYTICS_ROLES`, …). Out-of-scope reads raise `NotFound`.
- Implement every Behavior step in order. Wrap writes in `transaction.atomic()`; lock rows you
  check-then-update with `select_for_update()`.
- Raise one `common.errors` exception per LLD Error with a stable `code` and a customer-friendly message.
- Money: `Decimal` via `common.money`. Stock: `catalog.services.record_inventory_change()`.
- Where the LLD says "sends the user an order update Notification", call `common.events.order_updated()`.
  For any other Notification (low stock, machine alerts, complaints, failing refunds), call
  `notifications.services.notify(recipients, type, message, ...)` with recipients from
  `users.scope.managers_for/admins_for/repair_staff_for`, exactly as the LLD names them.
  Where it says "AuditLog", call `common.events.audit()`.
- Another slice's data: call its contract function (listed in `CLAUDE.md`), never its models.
- A scheduled job ("run every ...", "once a day"): a `@shared_task` in the app's `tasks.py` that calls
  the service, plus an entry in that file's `PERIODIC_TASKS`. Never edit settings or `celery.py`.
- Anything that depends on a later sprint: implement what you can and leave `TODO(Sprint N): ...`.

## 4. Expose it (only if the LLD says the app calls it)

- `serializers.py`: an input serializer with camelCase field names.
- `views.py`: a thin `APIView` — `valid(...)` → service → `Response`. Add `@extend_schema`.
- `urls.py`: a route under the app's existing prefixes.

## 5. Test it (`<app>/tests/test_<area>.py`)

One test per LLD Error, one happy path, and one permission test per role that must be refused.
Use `common.testing` (`make_world()`, `make_user()`, `make_store()`); put new factories in
`<app>/tests/factories.py`, not in `common/testing.py`.

## 6. Check

```bash
cd codepop_backend && python manage.py test <app> && cd .. && ruff check codepop_backend && black --check codepop_backend
```

Don't regenerate or commit `codepop_backend/openapi.yaml`; every merge request would conflict on it.
Dev A regenerates it on `master` once a week.

If the code had to differ from the LLD, don't edit `LowLevelDesign.md` in this merge request. List
the difference under "LLD differences" in the merge request description; Dev A applies those notes
in one LLD merge request each week.
