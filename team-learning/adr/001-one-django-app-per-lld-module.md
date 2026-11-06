# 001. One Django app per LLD module

- **Date:** 2026-11-02
- **Status:** proposed (first-pass refactor, pending team approval)

## Context
The old backend was one `backend` app with a 700-line `views.py`. The LLD splits the system
into seven modules with clear owners and function lists.

## Decision
Create one Django app per module (`users`, `catalog`, `orders`, `ai_recommendation`,
`chatbot`, `maintenance`, `forecasting`) plus `common`. Business logic lives in each app's
`services.py`, one function per LLD function. Views stay thin.

## Consequences
- Each team member can own one app end to end, so merge conflicts are rare.
- Cross-module calls go through the other module's `services.py`, never its models directly
  where the LLD names a function for it (e.g. AI uses `catalog.services.get_ingredients`).
- Migrations are per app; only the owner creates them.
