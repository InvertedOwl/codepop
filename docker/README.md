# Running three CodePop nodes

CodePop has no central server. Every store and supply hub runs its own node (Django, PostgreSQL,
Redis and a Celery worker), and nodes send each other their changes every couple of seconds. This
folder starts three nodes on one computer, so you can watch that happen:

| Node | Plays | Address on your computer |
| --- | --- | --- |
| `store1` | CodePop Logan Main (Region C) | http://localhost:8000 |
| `store2` | CodePop North Logan (Region C) | http://localhost:8001 |
| `hubc` | Logan Supply Hub (Region C) | http://localhost:8002 |

Everyday development doesn't need this: one backend with one database is enough. Use this to test
or demo store-to-store sync and offline stores.

## Start

You need Docker Desktop (on Windows it uses WSL 2). From the repository root:

```bash
docker compose -f docker/compose.yaml up --build
```

The first start takes a few minutes: it builds the image, seeds store 1's database, and copies it to
the other two nodes so every node starts with the same rows. Later starts take seconds. Wait for the
three web servers to log `Starting development server`.

The app works unchanged: it talks to store 1 on port 8000. To point it at store 2 instead, put
`EXPO_PUBLIC_API_URL=http://localhost:8001` in `codepop/.env.local` and restart Expo.

Every seeded account works on every node, with the password `CodePop-dev-2026!`
(`customer`, `superadmin`, `manager.loganmain`, ...). A login token from one store works at the others.

## Watch a change sync

1. Sign in as `customer` in the app (store 1) and favorite a drink.
2. Within about 2 seconds it is on the other nodes. Check with the API docs of store 2
   (http://localhost:8001/api/docs/), or:

   ```bash
   docker compose -f docker/compose.yaml exec store2 python manage.py sync_dev status
   ```

## Simulate an outage

```bash
docker compose -f docker/compose.yaml stop store2 worker2     # North Logan goes offline
# ...make changes at store 1 (port 8000)...
docker compose -f docker/compose.yaml start store2 worker2    # it comes back and catches up
docker compose -f docker/compose.yaml logs worker2 | grep "back online"
```

Store 1 keeps every change for North Logan in its outbox until North Logan confirms it, then sends
them oldest first. When North Logan's worker reaches its peers again, it sends `node_reconnected`
(queued card payments are retried then).

## Run the regression checks

With the nodes running, `docker/regression.py` drives the demo flow through the API and checks the
integration checklist: login across nodes, sync within 5 seconds both ways, order and payment, the
manager's order list, the backup copy at store 2, order history, staff scope, and line-by-line CSV
errors. It needs only Python (3.10 or newer, no packages). From the repository root:

```bash
python docker/regression.py                          # about 30 seconds
python docker/regression.py --outage                 # also stops and restarts store 2 (needs Docker)
python docker/regression.py --report results.md     # also saves the results as a Markdown table
```

Each check prints PASS or FAIL, and the exit status is 0 only when every check passes. When the stores
are closed (see the seeded hours), the order check schedules the order for later instead of starting it.
The checks add a little data (a favorite, an order, a rejected import); use `down -v` to start clean.
For nodes run without Docker, pass `--store1`/`--store2`/`--hub` URLs and `--stop-cmd`/`--start-cmd`.

## Stop, and start over

```bash
docker compose -f docker/compose.yaml down        # stop; the data is kept
docker compose -f docker/compose.yaml down -v     # stop and delete every node's data
```

After changing models or the seed, use `down -v` so the nodes are seeded again. Also use `down -v` after
an update that changes the database version (each node's PostgreSQL is version 17).

## Without Docker

Each step the containers run is a `manage.py` command, so the same setup works with three
databases on your own PostgreSQL. In short, for each node: give it its own `DATABASE_URL`,
`NODE_ID_FILE`, `NODE_PRIVATE_KEY_FILE` and `NODE_URLS`, seed node 1 and copy its database to the
others (`pg_dump` / `pg_restore`), run `python manage.py sync_dev become "store:<name>"` (or
`"hub:C"`), then `python manage.py sync_dev trust --dir <shared folder>`, and start
`runserver <port>` and `python manage.py sync_loop`. `node-entrypoint.sh` shows the exact order.
A one-command demo script for this is planned.

## Settings that matter

| Setting | Meaning |
| --- | --- |
| `NODE_URLS` | The other nodes and their addresses: `store:<name>=<url>,hub:<letter>=<url>` |
| `SYNC_PEERS` | Which of those this node sends changes to (default: all of them) |
| `SYNC_RELAY` | `true` on supply hubs: pass global and shipment changes on to other regions |
| `SYNC_INTERVAL_SECONDS` | How often the worker sends (default 2) |
| `FIELD_ENCRYPTION_KEY`, `EMAIL_HASH_KEY` | Must be the same on every node |
