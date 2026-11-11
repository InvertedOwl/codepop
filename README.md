# CodePop

A soda-ordering app: build a drink or let the AI create one, pick a store, pay, and collect
it from a pickup cooler with a code. CS 3450 team project.

| Folder | What it is |
| --- | --- |
| `codepop_backend/` | Django REST API (Python), one app per Low Level Design module |
| `codepop/` | React Native app (Expo) for iOS, Android, and web |
| `RequirementsDoc.md`, `RealHighLevelDesign.md`, `LowLevelDesign.md` | The design. The LLD is the source of truth for code |
| `CLAUDE.md`, `.claude/`, `team-learning/` | Team process files (conventions, Claude Code setup, handoff notes). Not part of the product; left out of `git archive` submission exports |

Commands below are for **Git Bash on Windows**; they also work in a macOS/Linux terminal
(where `python` may be `python3`).

## 1. Install the tools (once)

- **Python 3.12 or newer** — check with `python --version`
- **PostgreSQL 16** — [download](https://www.enterprisedb.com/downloads/postgres-postgresql-downloads).
  During install, set the `postgres` user's password to `password` (the dev default) or put
  your own in `codepop_backend/.env` later.
- **Node.js 20 or newer** — [download](https://nodejs.org/)
- **Redis** (for background jobs; optional until Sprint 2 jobs land) — see "Backend" below
- For phones: the **Expo Go** app, or the Android emulator from Android Studio.

## 2. Backend

```bash
# from the repo root
python -m venv .venv
source .venv/Scripts/activate        # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements/dev.txt

# create the database (once)
psql -U postgres -c "CREATE DATABASE codepop_database;"

cd codepop_backend
cp .env.example .env                 # dev defaults; edit if your Postgres password differs
python manage.py reset_db --seed     # creates tables + test data (asks to confirm)
python manage.py runserver 0.0.0.0:8000
```

Background and scheduled jobs (payment retries, machine shutdowns, low-stock checks, ...) run
in a Celery worker and need **Redis** (Windows: use Memurai or Redis in WSL/Docker). Start it in a
second terminal from `codepop_backend/`:

```bash
celery -A codepop_backend worker -B -l info          # Windows: add --pool=solo
```

No Redis yet? Set `CELERY_TASK_ALWAYS_EAGER=true` in `.env` and jobs run inline instead. Tests never need it.

- API docs: <http://localhost:8000/api/docs/>
- Data browser (Django admin): <http://localhost:8000/admin/>, sign in as `superadmin`

### Test accounts (created by `seed`)

Every account's password is `SEED_PASSWORD` from `.env` (default `CodePop-dev-2026!`).

| Username | Role |
| --- | --- |
| `customer` | account user with preferences and a favorite |
| `superadmin` | super admin (all stores; Django admin access) |
| `admin.logan` | admin for CodePop Logan Main |
| `manager.loganmain`, `manager.provo`, … | one manager per store |
| `logistics.a` … `logistics.g` | one logistics manager per region |
| `repair.c` | repair staff for all Region C stores |

The seed also creates 7 regions and supply hubs, 30 stores (20 in Region C), 79 ingredients,
9 menu drinks, and stock. Huckleberry is out of stock at Logan Main, to show availability.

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
npx expo start            # then press w (web), a (Android emulator), or scan the QR code with Expo Go
```

The app finds the backend automatically on web, the iOS simulator, and the Android emulator.
On a **physical phone**, create `codepop/.env.local` with your computer's LAN address:

```
EXPO_PUBLIC_API_URL=http://192.168.1.50:8000
```

## 4. How the code is organized

In short:

- Each backend app (`users`, `catalog`, `orders`, `ai_recommendation`, …) has `models.py`
  (LLD tables), `services.py` (one function per LLD function, all business logic), thin
  `views.py`, `serializers.py`, `urls.py`, and `tests/`.
- The app has `src/api/<module>.js` (one function per endpoint), `src/context/` (auth, cart,
  store), `src/screens/<module>/` (each with a `routes.js`), and `src/components/`.

## No internet for pip?

If `pip install` can't reach PyPI, download the packages on a machine that can and install
from the folder:

```bash
python -m pip download -r requirements/dev.txt -d wheelhouse
python -m pip install --no-index --find-links wheelhouse -r requirements/dev.txt
```
