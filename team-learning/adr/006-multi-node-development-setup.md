# 006. Running several nodes for development and demos

- **Date:** 2026-11-21
- **Status:** accepted (team, Sprint 2)

## Context
CodePop has no central server: every store and supply hub runs its own node, and stores sync
directly (Requirements: 5-second regional sync, offline operation). Two Sprint 2 integration
checks need several nodes running at once: "regional changes sync within 5 seconds" and "stores
keep working during an outage and sync afterwards". The LLD's Scope Notes left the deployment
model open. The final presentation also has another team follow our user manual to set up and run
the app, and we can't assume they have Docker or know how to use it.

## Decision
- **A. Docker Compose with 3 nodes** (`docker/compose.yaml`): two Region C stores (Logan Main,
  North Logan) and the Region C supply hub, each with its own PostgreSQL, web server and Celery
  worker, plus one Redis. Store 1 answers on port 8000, so the app needs no changes.
- **B. The same nodes without Docker**, for anyone who can't run Docker. Every step the Compose
  setup runs is an ordinary `manage.py` command (`sync_dev become`, `sync_dev trust`, `sync_loop`),
  so B is those commands with three databases and three ports.
- **Later (Sprint 3 or the user manual):** a one-command "demo mode" script built on B, so the
  other team can run a simulated multi-node setup without Docker. Not built yet; noted here so it
  is planned for.
- Everyday development stays single-node: one backend, one database, as now.

## Consequences
- Every node starts from a copy of one seeded database (ids must match), then `sync_dev become`
  tells each copy which node it is, and `sync_dev trust` trades public keys through a shared
  folder. In production a super_admin registers keys instead (LLD RegisterStore).
- Every node must share `FIELD_ENCRYPTION_KEY` and `EMAIL_HASH_KEY`, or nodes can't read each
  other's encrypted fields.
- Only the demo machine needs Docker. Nobody else's daily workflow changes.
- Dev A maintains `docker/` and the sync commands.
