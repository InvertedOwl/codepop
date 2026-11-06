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
| `chatbot`, `maintenance`, `forecasting` | Later sprints (empty shells) |
| `common` | Shared: `SyncedModel`, clock, ids, money, encryption, errors, providers, test factories |

Inside each app:

- `models.py` — tables. `db_table` = the LLD table name exactly (`userTable`, `orderTable`).
- `services.py` — **all business logic**, one function per LLD function (`CreateOrder` → `create_order`).
  The docstring names the LLD function. Services take a `caller` (User or None for guests) and
  check permissions themselves, from the caller's account, never from request data.
- `serializers.py` — request validation and response shapes (camelCase JSON, matching the LLD).
- `views.py` — thin: parse → call service → serialize. No business logic.
- `urls.py` — the app's routes; the root `codepop_backend/urls.py` mounts them under `/api/v1/`.
- `tests/` — `test_models.py`, `test_services.py`, `test_api.py`.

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
- Hooks for later sprints: call `common.events.order_updated()` / `common.events.audit()` where the LLD says
  "sends a Notification" / "writes an AuditLog entry". Mark unfinished LLD behavior with `TODO(Sprint N): ...`.

## Commands (run from `codepop_backend/`, virtualenv active)

```bash
python manage.py test                 # all backend tests (uses test settings, no .env needed)
python manage.py reset_db --seed      # drop + migrate + seed the dev database
python manage.py runserver 0.0.0.0:8000
ruff check . && black --check .       # lint (config in /pyproject.toml)
python manage.py makemigrations <app> # only the app's owner creates its migrations
```

## Frontend layout (`codepop/`)

- `src/api/endpoints.js` — one function per backend endpoint, named after the LLD function. Screens never call `fetch`.
- `src/api/client.js` — HTTP, timeouts, and `ApiError` (`error.message` is safe to show users; branch on `error.code`).
- `src/context/` — `AuthContext` (token, user, agreement), `CartContext`, `StoreContext` (selected store).
- `src/screens/` — one file per screen; register new screens in `src/navigation/RootNavigator.js`.
- `src/components/` — shared UI (`Screen`, `Button`, `Feedback` for loading/error/empty, `Choice` chips).
- Every screen handles loading, empty, and error states. Never show selection by color alone.
- Money arrives as strings (`"3.50"`); format with `utils/format.money`. Show server totals at checkout.

Commands (from `codepop/`): `npm install`, `npx expo start`. Backend URL logic: `src/api/config.js`.

## Working rules

- Work on your own branch: `<name>/<module>-<feature>`. Small merge requests, one reviewer, CI green.
- Write or update tests with every change. A service function is not done until its LLD "Errors" are tested.
- Learning notes, retros, and demo material go in `team-learning/` only. Product code must never import
  or link to `team-learning/` or `.claude/`.
