# Handoff: start here if you're taking over

First written 2026-11-02 at the end of the first-pass refactor; updated 2026-11-13 after Phase 0.
The plan for Sprints 2 and 3 is the "CodePop Sprint 2–3 Work Plan" doc in the team's Claude project.
`CLAUDE.md` has the ownership table, the cross-slice contracts and the working rules.

## Team (Sprints 2–3)

| Slice | Owner | Owns |
| --- | --- | --- |
| A · Platform & Sync | Brandon (Sprint 1 lead) | `common`, settings, CI, Celery, sync |
| B · Accounts & Admin | Karter | `users`, admin dashboards |
| C · Orders, Pickup & Revenue | Thomas | `orders`, payments |
| D · Inventory, Supply & Forecasting | Wesley | `catalog`, `forecasting` |
| E · Machines; Refunds & Remakes | Hser Nay | `maintenance`, chatbot refunds and remakes (Sprint 3) |
| F · AI, Support & Notifications | Peter (also Sprint 2 lead) | `ai_recommendation`, `chatbot`, `notifications` |

Sprint 2 lead: Peter, taking over from Brandon (Sprint 1 lead).

## Where things stand (2026-11-13)

| Area | State |
| --- | --- |
| `master` | Sprint 1 baseline (tag `sprint1-baseline`), the Stripe fixes, both Phase 0 branches (backend and app), the CI settings fix, and the Phase 0 follow-ups (`CODEOWNERS`, the Expo web build CI job) |
| Tests | 108 backend tests pass; ruff, black and `makemigrations --check` are clean |
| Backend | 9 apps, one per LLD module plus `notifications` (ADR 005). Every cross-slice contract exists as a stub with its final signature. Celery + Redis are wired in, with no jobs yet. `csvImport` and `common.csv` are ready for both CSV imports |
| Seed data | Each app's `seed.py`; matches the Requirements "Test Data" except machines (Sprint 2) |
| Payments | Fake provider by default; Stripe test mode works with stripe-python 16 (metadata and webhook fixes) |
| App (Expo) | Screens in `src/screens/<module>/` with a `routes.js` each, one API file per module, staff home by role, and the manager dashboard shell with six placeholder panels; admin, super-admin, repair and supply dashboard shells |
| Open merge request | `brandon/docs-team-names`: team names in `CLAUDE.md` and this handoff |

### Not verified yet

1. Walk the whole demo script (`demo.md`) on web, including location-based store selection.
2. Repeat on the Android emulator, and run `npx expo-doctor`.
3. `npx expo install --check` after any dependency change; it must report no mismatches.

## How to run everything

See the root `README.md`. Short version: backend `reset_db --seed` then `runserver 0.0.0.0:8000`;
app `npx expo start`. After pulling Phase 0, run `pip install -r requirements/dev.txt` again
(it adds Celery). Background jobs need Redis; tests don't.

## Decisions

- Adopted the first pass: squash-merged to `master` on 2026-11-06 and tagged `sprint1-baseline`.
- Still open (decide on Sprint 2 day 1): the store-node deployment model for running 2–3 nodes
  locally, and Region C's neighboring regions (the seed assumes F, Phoenix, and G, Boise).
- Login tokens move to per-node keys in Sprint 2 (`users/keys.py`, Karter; ADR 002).
- Staff use the Django admin at `/admin/` until their dashboards are built.

## Sprint 2 work

The work plan has each person's Sprint 2 and Sprint 3 work by week. Search the code for
`TODO(Sprint 2)` to find the hooks already waiting for it.

## Ground rules that keep merges painless

- Branch per task: `<name>/<module>-<feature>`, cut from the latest `master`, merged within a few days.
- Only a module's owner makes migrations in that app. On a migration conflict, delete your
  unmerged migration and run `makemigrations` again.
- Shared files (`settings/`, root `urls.py`, `common/`, `RootNavigator.js`) go through Brandon (Dev A; see `CLAUDE.md`).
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
