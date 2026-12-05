# Demo script: CodePop with three nodes

About 6 minutes. Goal: show the app working end to end, and show that there is **no central server**:
two stores and a supply hub each run their own node and sync. Every button name below matches the
current app. Setup is the same as `USER_MANUAL.md` Setup A.

## Before the demo (10 minutes ahead)

```bash
docker compose -f docker/compose.yaml down -v          # fresh test data
docker compose -f docker/compose.yaml up --build       # wait for three "Starting development server"
cd codepop && npx expo start --web                     # second terminal
```

Open these tabs:

1. The app: <http://localhost:8081> (signed out)
2. Store 2's data browser: <http://localhost:8001/admin/users/favoritedrink/>, signed in as `superadmin`
3. A third terminal in the repository root, for the outage commands

Check the time: Logan Main is open 6:00 AM to 1:00 AM Mountain. If it's closed, use **Schedule a time**
in step 1. If the Home store label says "(closed now)" when it's open, choose the store again (known
label bug; checkout uses the current hours).

All passwords: `CodePop-dev-2026!`

## Script

1. **Guest order (1.5 min).** **Generate Drink** → choose **CodePop Logan Main** → show the AI drink →
   **Add to cart**. **Browse Menu**: Huckleberry Sprite is unavailable at this store. **Cart** →
   **Checkout** → **Start now** → **Place order and pay** → **Pay (test card succeeds)** → pickup code
   and QR code → **Start my order**.
2. **Manager (1 min).** Sign in as `manager.loganmain` → **Staff tools** → open **Orders and coolers** →
   the guest order → **Put in cooler …** → **Handed to customer**. Point out that a manager only sees
   their own store; the server enforces it.
3. **Customer and sync (1.5 min).** Sign in as `customer`. **Flavor preferences**: Lavender is disliked,
   so the AI never uses it. **Browse Menu** → **♡ Save** on a drink. Switch to tab 2 and refresh: the
   favorite is already at North Logan (about 2 seconds; the requirement is 5).
4. **Store outage (1.5 min).** In the terminal:

   ```bash
   docker compose -f docker/compose.yaml stop store2 worker2
   ```

   In the app, save another favorite: Logan Main keeps working. Then:

   ```bash
   docker compose -f docker/compose.yaml start store2 worker2
   docker compose -f docker/compose.yaml logs worker2 | grep "back online"
   ```

   Refresh tab 2: the change made during the outage arrived. Optional:
   `docker compose -f docker/compose.yaml exec store2 python manage.py sync_dev status`.
5. **Wrap-up (30 s).** Each store and hub is a full node with its own database, web server and background worker. Changes are
   signed, sent by tier (store, region, global), and held in an outbox until the peer confirms them.
   Payments, push and email use test providers.

## If something goes wrong

- Docker won't start: run the single-node setup (`USER_MANUAL.md` Setup B) and skip steps 3–4's sync
  parts.
- App fails to build with "Unable to resolve …": `npm install` in `codepop/`, then
  `npx expo start --web --clear`.
