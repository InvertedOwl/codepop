# Handoff: start here if you're taking over

Written 2026-11-02 at the end of the first-pass refactor (branch `refactor/first-pass`).
The plan behind this work is the "CodePop First-Pass Refactor Plan" doc in the team's
Claude project.

## Where things stand

| Area | State |
| --- | --- |
| Backend structure | Done: one Django app per LLD module, `services.py` holds the logic |
| Sprint 1 schema | Done: users, stores, regions, hubs, nodes, ingredients, drinks, inventory, orders, payments, refunds, revenue, QR codes |
| Seed data | Done: matches the Requirements "Test Data" section, except machines (Sprint 2) |
| Sprint 1 API | Done and tested (74 backend tests): auth, menu, ingredients, custom drinks, AI drinks, favorites, preferences, nearby stores, orders, payments |
| Payments | Fake provider (default, offline) and Stripe test-mode adapter. Queued payments and the refund webhook are Sprint 2 |
| App (Expo) | Rewritten for the new API with the whole Sprint 1 customer flow. Runs on web (Expo SDK 56, versions pinned); not yet tried on Android or iOS |
| Staff dashboards | Placeholder screen; Django admin at `/admin/` meanwhile |
| Independent review | Done; 7 issues fixed with regression tests (`review-2026-11-02.md`) |

### Not verified yet — do this first

The app starts and mostly works on the web build. Still to do:

1. Walk the whole demo script (`demo.md`) on web, including location-based store selection.
2. `npx expo install --check` after any dependency change; it must report no mismatches.
3. Repeat on the Android emulator. Expect small layout fixes; the logic is shared.
4. Run `npx expo-doctor` and fix what it reports.

## How to run everything

See the root `README.md`. Short version: backend `reset_db --seed` then `runserver 0.0.0.0:8000`;
app `npx expo start`.

## Decisions waiting on the team

- **Adopt this branch?** If yes: squash-merge to `master`, tag `sprint1-baseline`, then
  split work by module (table below). If no: keep it as a reference.
- Neighboring regions of Region C: the seed assumes F (Phoenix) and G (Boise). Requirements
  "Areas Requiring Additional Requirements Gathering" #2. Change `common/seed_data.py` if needed.
- Login tokens: JWT signed with the server secret for now. Sprint 2 should sign with each node's
  key (ADR 002).
- Whether staff should keep using Django admin until the dashboards exist.

## Sprint 2 work, by module (suggested owners: one person per row)

| Module / app | Next tasks (LLD functions and tables) |
| --- | --- |
| Platform & sync (`common`) | `syncOutbox`/`syncTombstone`/`syncPeerState`, Celery + Redis, outbox worker (5-second regional sync), `ProcessQueuedPayments`, node keys for JWT signing, running 2–3 nodes locally |
| User Management (`users`) | `UpdateStaffAssignments`, `EditUser`/`DeleteUser` (anonymize), `SetUserFrozen`, appeals, email confirmation, `notification` + push devices, admin/super admin dashboards, new-user tutorial (S) |
| Order Management (`orders`) | `pickupCooler`, `ready`/`picked_up`/`thrown_out` transitions, `VerifyPickupCode`, `ExpireCoolerOrders`, `AdvanceScheduledOrders`, geolocation start (`ReportUserLocation`), revenue + expenses, manager dashboard order/revenue panels |
| Soda Catalog (`catalog`) | Low-stock checks (`CheckForecastedShortages`), shipments, `RequestSupplies`, preset/seasonal menu (C) |
| AI (`ai_recommendation`, `chatbot`) | `rating` table + `RateDrink`, ratings in taste profiles, `GetRecommendations`, `GetDrinkTrends`; Sprint 3 chatbot, refund requests, remakes |
| Machine Maintenance (`maintenance`) | `machine`, `maintenanceSchedule`, `machineStatusLog`, status rules + auto-shutdown, maintenance CSV import (10,000 rows < 2 s), `PlanRepairRoute`, repair dashboard |
| Supply Forecasting (`forecasting`) | `supplyUsageRecord`, CSV import, Prophet/SARIMA forecasts (`requirements/ai.txt`), supply schedules, logistics dashboard |

Search the code for `TODO(Sprint 2)` to find every hook already waiting for this work.

## Ground rules that keep merges painless

- Branch per task: `<name>/<module>-<feature>`, cut from the latest `master`, merged within a few days.
- Only a module's owner makes migrations in that app. On a migration conflict, delete your
  unmerged migration and run `makemigrations` again.
- Shared files (`settings/`, root `urls.py`, `common/`, `RootNavigator.js`) go through Dev A (see `CLAUDE.md`).
- CI must be green: lint, tests, and `makemigrations --check`.

## Using Claude Code on this repo

- `CLAUDE.md` loads automatically and carries the conventions. Update it when the team agrees on a new rule.
- Project skills in `.claude/skills/`:
  - `lld-function`: "implement VerifyPickupCode" → service, endpoint, tests in the house style.
  - `lld-table`: "add the pickupCooler table" → model, constraints, migration, tests.
- `.claude/settings.json` formats Python after every edit (black + ruff).
- Before merging, ask a fresh session to review your diff against the LLD; see `review-2026-11-02.md`
  for what that caught.

## Gotchas

- **Line endings:** `.gitattributes` normalizes them. If Git shows every file as modified on
  Windows, run `git add --renormalize .` once and commit.
- `manage.py test` uses its own settings and never needs `.env`.
- `reset_db` only runs with `DEBUG` on, and deletes everything.
- Money is a string in JSON (`"3.50"`). Never add up floats for totals; show the server's numbers.
- A drink is never edited. "Editing" makes a new drink, so past orders keep their recipe.
