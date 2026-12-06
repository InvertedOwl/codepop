# CodePop

A soda-ordering app: build a drink or let the AI create one, pick a store, pay, and collect
it from a pickup cooler with a code. CS 3450 team project.

> **Reviewing or trying the app?** Follow **[USER_MANUAL.md](USER_MANUAL.md)**: step-by-step setup,
> test accounts, and a guided tour. This README is the developer reference.

| Folder | What it is |
| --- | --- |
| `codepop_backend/` | Django REST API (Python), one app per Low Level Design module |
| `codepop/` | React Native app (Expo SDK 58, React Native 0.88) for iOS, Android, and web |
| `docker/` | Three nodes (two stores and a supply hub) on one computer, for the multi-node demo |
| `USER_MANUAL.md`, `docs/user-manual/` | Setup and walkthrough for people running the app for the first time, and its screenshots |
| `RequirementsDoc.md`, `RealHighLevelDesign.md`, `LowLevelDesign.md` | The design. The LLD is the source of truth for code |
| `CLAUDE.md`, `.claude/`, `team-learning/` | Team process files (conventions, Claude Code setup, handoff notes). Not part of the product; left out of `git archive` submission exports |

Commands below are for **Git Bash on Windows**; they also work in a macOS/Linux terminal
(where `python` may be `python3`).

## 0. Get the code

```bash
git clone git@gitlab.cs.usu.edu:fa26-cs3450-grp3/codepop.git        # SSH: needs a key on your GitLab profile
# git clone https://gitlab.cs.usu.edu/fa26-cs3450-grp3/codepop.git  # or HTTPS: asks for your GitLab login
cd codepop
```

Use one of the two. SSH avoids a password prompt on every pull and push. All commands below start from
this repository folder.

## 1. Install the tools (once)

- **Python 3.12 or 3.13** — check with `python --version` (3.10 and 3.11 fail on `datetime.UTC`)
- **PostgreSQL 16 or 17** — [download](https://www.postgresql.org/download/)
  (the Docker setup uses 17).
  During install, set the `postgres` user's password to `password` (the dev default) or put
  your own in `codepop_backend/.env` later.
- **Node.js 22.13 or newer** (22 LTS or 24 LTS) — [download](https://nodejs.org/). Expo SDK 58 and
  React Native 0.88 don't support Node 20.
- **Redis** (optional; for background jobs) — see "Backend" below
- For phones: the **Expo Go** app (an up-to-date version that runs SDK 58), or the Android emulator
  from Android Studio.
- **Docker Desktop** (optional) — only for running three nodes; see "Run three store nodes" below.
  The Docker setup needs no Python or PostgreSQL on your computer.

## 2. Backend

```bash
# from the repo root
python -m venv .venv
source .venv/Scripts/activate        # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements/dev.txt

# create the database (once)
psql -U postgres -c "CREATE DATABASE codepop_database;"
# Windows: if psql isn't found, use "/c/Program Files/PostgreSQL/<version>/bin/psql", or pgAdmin

cd codepop_backend
cp .env.example .env                 # dev defaults; edit if your Postgres password differs
python manage.py reset_db --seed --yes   # creates tables + test data (--yes skips the confirmation)
python manage.py runserver 0.0.0.0:8000
```

Background and scheduled jobs (payment retries, machine shutdowns, low-stock checks, ...) run
in a Celery worker and need **Redis** (Windows: use Memurai or Redis in WSL/Docker). Start it in a
second terminal from `codepop_backend/`:

```bash
celery -A codepop_backend worker -B -l info          # Windows: add --pool=solo
```

No Redis? The app still works: requests that would queue a job log a warning and skip it, and the
scheduled jobs simply don't run. To run jobs inline instead, set `CELERY_TASK_ALWAYS_EAGER=true` in
`.env`. Tests never need Redis.

- API docs: <http://localhost:8000/api/docs/>
- Data browser (Django admin): <http://localhost:8000/admin/>, sign in as `superadmin`

### Test accounts (created by `seed`)

Every account's password is `SEED_PASSWORD` from `.env` (default `CodePop-dev-2026!`).

| Username | Role |
| --- | --- |
| `customer` | account user with preferences and a favorite |
| `superadmin` | super admin (all stores; Django admin access) |
| `admin.logan` | admin for CodePop Logan Main |
| `manager.loganmain`, `manager.northlogan`, … | one manager per store (`manager.<town>`) |
| `logistics.a` … `logistics.g` | one logistics manager per region (`logistics.c` is Region C) |
| `repair.c` | repair staff for all Region C stores |

The seed also creates 7 regions and supply hubs, 30 stores (20 in Region C), 79 ingredients,
9 menu drinks, and stock. Huckleberry is out of stock at Logan Main, to show availability.
Store hours are real (Mountain Time): Logan Main is open 6:00 AM to 1:00 AM, most other stores
7:00 AM to 10:00 PM; outside them, checkout only offers a scheduled time.

### Payments are in test mode

`PAYMENT_PROVIDER=fake` (the default) never contacts a payment company. After you place an
order, the app shows a **Test checkout** screen where you choose whether the "card" succeeds or
is declined. To try Stripe's real checkout sheet instead, use Stripe **test** keys:
`PAYMENT_PROVIDER=stripe` and `STRIPE_SECRET_KEY=sk_test_...` in `.env`, and
`EXPO_PUBLIC_STRIPE_PUBLISHABLE_KEY=pk_test_...` in `codepop/.env.local` (native apps only).

### Tests and lint

```bash
cd codepop_backend
python manage.py test                 # no .env needed
cd .. && ruff check codepop_backend && black --check codepop_backend
```

## 3. App (Expo)

```bash
cd codepop
npm install
npx expo start --web      # opens http://localhost:8081
# or: npx expo start, then press a (Android emulator) or scan the QR code with Expo Go
```

The app finds the backend automatically on web, the iOS simulator, and the Android emulator.
On a **physical phone**, create `codepop/.env.local` with your computer's LAN address:

```
EXPO_PUBLIC_API_URL=http://192.168.1.50:8000
```

## 4. Run three store nodes (optional)

CodePop has no central server: every store and supply hub runs its own node, and nodes sync their
changes every couple of seconds. To run two Region C stores and the Region C supply hub on one
computer (Docker Desktop must be running):

```bash
docker compose -f docker/compose.yaml up --build     # first start takes several minutes
```

Store 1 (Logan Main) answers on port 8000, so the app works unchanged; store 2 (North Logan) is on
8001 and the hub on 8002. Stop with `docker compose -f docker/compose.yaml down` (add `-v` to delete
the data). Stop any single-node `runserver` first, since both use port 8000. See
[`docker/README.md`](docker/README.md) for watching a change sync, simulating an outage, and the
node settings. Running several nodes without Docker isn't scripted yet.

## 5. How the code is organized

In short:

- Each backend app (`users`, `catalog`, `orders`, `ai_recommendation`, …) has `models.py`
  (LLD tables), `services.py` (one function per LLD function, all business logic), thin
  `views.py`, `serializers.py`, `urls.py`, and `tests/`.
- The app has `src/api/<module>.js` (one function per endpoint), `src/context/` (auth, cart,
  store), `src/screens/<module>/` (each with a `routes.js`), and `src/components/`.

## Support

Contact details for users are in [USER_MANUAL.md](USER_MANUAL.md), section 12 "Contact and support".
They're placeholders for now (`support@codepop.example`, `https://support.codepop.example`).

## No internet for pip?

If `pip install` can't reach PyPI, download the packages on a machine that can and install
from the folder:

```bash
python -m pip download -r requirements/dev.txt -d wheelhouse
python -m pip install --no-index --find-links wheelhouse -r requirements/dev.txt
```
