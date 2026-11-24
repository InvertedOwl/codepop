# CodePop — instructions for Claude Code (and humans)

CodePop is a CS 3450 team project: a soda-ordering app with a Django REST backend
(`codepop_backend/`) and a React Native (Expo) app (`codepop/`). The design lives in
three docs at the repo root. When code and docs disagree, the docs win unless the
team has agreed otherwise; then update the doc in the same merge request.

- `RequirementsDoc.md` — what to build (MoSCoW priorities)
- `RealHighLevelDesign.md` — architecture
- `LowLevelDesign.md` — tables, module functions, backlog. **The source of truth for code.**

## Backend layout: one Django app per LLD module

| App | LLD module |
| --- | --- |
| `users` | User Management (users, stores, regions, nodes, auth, preferences, favorites) |
| `catalog` | Soda Catalog (ingredients, drinks, inventory) |
| `orders` | Order Management (orders, payments, refunds, pickup codes, nearby stores) |
| `ai_recommendation` | AI Recommendation (GenerateDrink, taste profile, popular ingredients) |
| `chatbot` | AI Chatbot (support tickets, chat; Refund and Remake services in `refunds.py` / `remakes.py`) |
| `maintenance` | Machine Maintenance (machines, schedules, status log) |
| `forecasting` | Supply Forecasting (usage records, forecasts, supply schedules) |
| `notifications` | The LLD's notification, notificationIngredient and pushDevice tables and functions (ADR 005) |
| `common` | Shared: `SyncedModel`, clock, ids, money, encryption, errors, providers, `csvImport`, sync, seeding, scheduling |

Inside each app:

- `models.py` — tables. `db_table` = the LLD table name exactly (`userTable`, `orderTable`).
- `services.py` — **all business logic**, one function per LLD function (`CreateOrder` → `create_order`).
  The docstring names the LLD function. Services take a `caller` (User or None for guests) and
  check permissions themselves, from the caller's account, never from request data.
- `serializers.py` — request validation and response shapes (camelCase JSON, matching the LLD).
- `views.py` — thin: parse → call service → serialize. No business logic.
- `urls.py` — the app's routes; the root `codepop_backend/urls.py` already mounts every app under `/api/v1/`.
- `seed.py` — the app's dev data as `SEED_STEPS = [(order, function)]` (order numbers in `common/seeding.py`).
- `tasks.py` — Celery jobs that call services, and the app's `PERIODIC_TASKS` schedule (`common/scheduling.py`).
- `tests/` — `test_models.py`, `test_services.py`, `test_api.py`, and `factories.py` for the app's own test data.

## Conventions (follow these exactly)

- **Field names:** LLD camelCase → Python snake_case (`homeStoreId` → `home_store`, column `home_store_id`).
- **Every synced table extends `common.models.SyncedModel`** (UUID id, `updated_at`, `origin_node`, `version`).
  Rows identified by a unique field combination set `deterministic_id_fields` (LLD "Deterministic IDs").
- **Never hard-delete** users, stores, ingredients, drinks, orders. Deactivate, cancel, or anonymize (LLD Conventions).
- **Money is `Decimal`**, never float. Use `common.money` (`MoneyField`, `to_money`, `to_cents`).
- **Stock changes only via** `catalog.services.record_inventory_change()`.
- **Errors:** raise `common.errors` exceptions (`InvalidInput`, `NotFound`, `NotPermitted`, `Conflict`,
  `ProviderUnavailable`) with a stable `code` and a message a customer can understand.
- **External services go through adapters** in `common/providers/` (`PAYMENT_PROVIDER=fake|stripe`).
  Never call Stripe (or any vendor SDK) directly from a service.
- **Prices, totals, and permissions are computed on the server.** Ignore any price or role the app sends.
- **Notifications:** an order update → `common.events.order_updated()`. Any other Notification →
  `notifications.services.notify(recipients, type, message, ...)` with recipients from
  `users.scope.managers_for/admins_for/repair_staff_for`, as the LLD function names them.
  "Writes an AuditLog entry" → `common.events.audit(actor, action, target, details)`; pass the model
  instance as `target` (a bare id needs `entity_type=`). Details never hold personal values; known personal
  keys (`email`, `name`, ...) are stored as "(changed)". `auditLog` is append-only, so `manage.py flush`
  fails; use `reset_db`. Mark unfinished LLD behavior with `TODO(Sprint N): ...`.
- **Deleting a synced row** (preference, favorite, order item): `obj.delete()` or `common.sync.delete_synced(obj)`;
  both record a tombstone and an outbox row. Never `queryset.delete()`: it skips both, so other nodes never
  hear about the delete. Loop over the rows and delete each one instead.
- **Every `save()` of a synced row writes a `syncOutbox` row** in the same transaction (`common/outbox.py`).
  `bulk_create()` and `queryset.update()` skip it: call `stamp_sync_fields()` on each object first and
  `common.outbox.record_changes(objs, "create" | "update")` after, or the change never leaves this node.
  Over 200 objects, `record_changes` saves one `syncBulkChange` row and the sync worker writes the outbox
  rows later, so big imports stay fast. A new synced table also needs a row in `common/sync_tiers.py`.
- **Sync worker:** `common/sync_engine.py` sends the outbox to peers every 2 s (Celery `common.sync_push`, or
  `manage.py sync_loop` without Celery) and applies their batches. A single dev node has no peers
  (`NODE_URLS` empty) and just clears its outbox. Three nodes: `docker/README.md`.
- **Another slice's data:** call its contract function (table below), never its models or tables.
- **CSV imports:** `common.csv` (`start_import`, `read_csv`, `validate_rows`, `finish_import`), errors as `{line, field, message}`.

## Commands (run from `codepop_backend/`, virtualenv active)

```bash
python manage.py test                 # all backend tests (uses test settings, no .env needed)
python manage.py reset_db --seed      # drop + migrate + seed the dev database
python manage.py runserver 0.0.0.0:8000
ruff check . && black --check .       # lint (config in /pyproject.toml)
python manage.py makemigrations <app> # only the app's owner creates its migrations
celery -A codepop_backend worker -B -l info   # background + scheduled jobs; needs Redis (Windows: add --pool=solo)
python manage.py sync_loop            # the sync worker alone, without Celery (multi-node demos)
docker compose -f ../docker/compose.yaml up --build   # three nodes that sync (docker/README.md)
```

Tests run Celery jobs inline (`CELERY_TASK_ALWAYS_EAGER`), so `manage.py test` never needs Redis.

## Who owns what (Sprint 2–3)

Only the owner edits a row's files and makes its migrations. Names as of 2026-11-13. Peter (Dev F) also
leads Sprint 2. The team list is also in `team-learning/handoff.md`.

| Dev | Slice | Backend | App (`codepop/src/`) |
| --- | --- | --- | --- |
| A · Brandon | Platform & Sync | `common` (incl. `csvImport`, sync, `auditLog`), `codepop_backend/` (settings, urls, celery), `requirements/`, CI, `CODEOWNERS` | `components/` (incl. the `Dashboard.js` shell), `context/`, `api/client.js`, `api/config.js`, `navigation/`, `App.js`, `theme.js`, `utils/` |
| B · Karter | Accounts & Admin | `users` (incl. `rating`, `appeal`, `keys.py`), `common/seed_data.py`, `common/providers/email.py` | `screens/users/` (incl. StaffHome, the manager/admin/super-admin dashboard screens, `managerPanels.js`), `api/users.js`, `hooks/useFavorites.js`, `hooks/useAccessibleInterfaces.js`, `hooks/useProfilePicture.js` |
| C · Thomas | Orders, Pickup & Revenue | `orders`, `common/providers/payments.py` | `screens/orders/`, `api/orders.js`, `payments/` |
| D · Wesley | Inventory, Supply & Forecasting | `catalog`, `forecasting` | `screens/catalog/` (incl. the supply/logistics dashboard), `api/catalog.js`, `api/forecasting.js` |
| E · Hser Nay | Machines; Refunds & Remakes (Sprint 3) | `maintenance`, `chatbot/refunds.py`, `chatbot/remakes.py` | `screens/maintenance/` (incl. the repair dashboard), `api/maintenance.js`, refund-requests panel |
| F · Peter | AI, Support & Notifications | `ai_recommendation`, `chatbot` (rest), `notifications`, `common/providers/ai.py`, `common/providers/push.py` | `screens/ai/` (chat, Alerts and Complaints panels), `api/ai.js`, `api/notifications.js`, `api/chatbot.js`, `hooks/usePopularDrinks.js` |

## Cross-slice contracts

These exist now with their final signatures; stubs return safe defaults until the owner fills
them in. Changing a signature is its own merge request (stub + tests only), tagged to the users.

| Contract | Owner → users |
| --- | --- |
| `notifications.services.notify(recipients, type, message, *, store, order, inventory, machine, ingredients, alert_kind, qr_code)` | F → B, C, D, E |
| `notifications.services.recently_notified(...)`, `already_reported_ingredients(...)` | F → D, E |
| `common.events.order_updated(order, message)` | F → C |
| `users.scope.managers_for(store)`, `admins_for(store)`, `repair_staff_for(store)` | B → C, D, E, F |
| `users.services.get_ratings_for(user=None, drink_ids=None)` | B → D, F |
| `users.keys.sign(payload)`, `verify(node_id, payload, signature)` | B → A |
| `chatbot.services.open_rating_complaint(rating, comment=None)` | F → B |
| `maintenance.services.store_can_fill_orders(store_id)` | E → C |
| `orders.services.create_order(..., original_order_id=...)`, `refund_payment`, `update_order` | C → E |
| `common.csv` (`CsvImport`, `read_csv`, `validate_rows`, ...) | A → D, E |
| `common.sync` (`delete_synced`, `known_store_fan_out(user, fetch, **params)`, `@fan_out_query`, `known_store_ids`, `node_reconnected`) | A → B, C, F |
| `common.events.audit(...)` | A → everyone |
| `common/providers/ai.py`, `push.py`, `email.py` | A stubs → F (ai, push), B (email) |

## Frontend layout (`codepop/`)

- `src/api/<module>.js` — one file per module (`users.js`, `orders.js`, `catalog.js`, `ai.js`, ...), one function per
  backend endpoint, named after the LLD function. Screens never call `fetch`. A module without a file yet creates
  its own when it adds its first endpoint.
- `src/api/client.js` — HTTP, timeouts, and `ApiError` (`error.message` is safe to show users; branch on `error.code`).
- `src/context/` — `AuthContext` (token, user, agreement), `CartContext`, `StoreContext` (selected store).
- `src/screens/<module>/` — the module's screens plus a `routes.js` that exports `screens` (name, component,
  title) and `managerPanels` (key, title, component). Add a screen or manager-dashboard panel there, never in
  `RootNavigator.js`, `managerPanels.js`, or the dashboard screens. Panels live in `src/screens/<module>/panels/`.
- `src/hooks/useAccessibleInterfaces.js` — which staff dashboards a role may open (LLD GetAccessibleInterfaces).
  Staff pages wrap their content in `StaffPage` from `src/components/Dashboard.js`.
- `src/components/` — shared UI (`Screen`, `Button`, `Feedback` for loading/error/empty, `Choice` chips).
- Every screen handles loading, empty, and error states. Never show selection by color alone.
- Money arrives as strings (`"3.50"`); format with `utils/format.money`. Show server totals at checkout.

Commands (from `codepop/`): `npm install`, `npx expo start`. Backend URL logic: `src/api/config.js`.

## Working rules

- Work on your own branch: `<name>/<module>-<feature>`. Small merge requests, one reviewer, CI green.
- Commit messages and merge request descriptions never include session or chat links, tokens, keys,
  passwords, or personal details. A `Co-Authored-By:` trailer naming the AI tool is fine.
- A merge request touches only its owner's files (table above). Shared files (`codepop_backend/`
  settings and urls, `requirements/`, CI, `common/`) change only through Dev A.
- Don't commit `codepop_backend/openapi.yaml` or edit `LowLevelDesign.md` in a feature merge request.
  List LLD differences in the merge request description; Dev A applies them and regenerates the
  OpenAPI file once a week.
- `common/testing.py` is frozen; new test factories go in `<app>/tests/factories.py`.
- Write or update tests with every change. A service function is not done until its LLD "Errors" are tested.
- Learning notes, retros, and demo material go in `team-learning/` only. Product code must never import
  or link to `team-learning/` or `.claude/`.
