# CodePop User Manual

CodePop is a soda-ordering app. A customer builds a drink (or lets the AI make one), picks a store,
pays, and collects the drink from a pickup cooler with a code. Store staff get dashboards for
orders, inventory, machines and revenue.

**CodePop has no central server.** Every store and every supply hub runs its own copy of the
backend (a *node*) with its own database. The nodes send each other their changes every couple of
seconds, and a store keeps working if it loses its connection. This manual shows you how to run
three nodes on your own computer and watch them sync.

Everything runs on your computer. No accounts, keys or internet services are needed: payments,
push notifications and the support chatbot all use built-in test versions.

> **Windows users:** run every command in **Git Bash** (installed with Git). On macOS or Linux, use
> the Terminal.

---

## 1. Choose a setup

| | **Setup A: three store nodes** (recommended) | **Setup B: one node, no Docker** |
| --- | --- | --- |
| Shows | Two stores and a supply hub syncing, and a store going offline | The whole app on a single store |
| You install | Git, Node.js, **Docker Desktop** | Git, Node.js, **Python**, **PostgreSQL** |
| Time | About 20–30 minutes (mostly downloads) | About 30–45 minutes |

Use Setup B if Docker Desktop won't run on your computer (some school-managed laptops block it).
Both setups use the same app and the same test accounts.

---

## 2. Install the tools (once)

**Everyone:**

| Tool | Version | Download | Check it worked |
| --- | --- | --- | --- |
| Git | any recent | <https://git-scm.com/downloads> | `git --version` |
| Node.js | **22 LTS (22.13 or newer)** | <https://nodejs.org/> | `node --version` |

Node 20 is too old for this version of the app's framework (Expo SDK 58).

**Setup A only:**

| Tool | Download | Check it worked |
| --- | --- | --- |
| Docker Desktop | <https://www.docker.com/products/docker-desktop/> | `docker info` prints a **Server:** section |

On Windows, Docker Desktop uses WSL 2. Accept it if the installer offers to set it up, and restart
when asked. Then start Docker Desktop and wait until it says **Engine running**.

**Setup B only:**

| Tool | Version | Download | Check it worked |
| --- | --- | --- | --- |
| Python | **3.12 or 3.13** | <https://www.python.org/downloads/> | `python --version` |
| PostgreSQL | **16 or 17** | <https://www.postgresql.org/download/> | see step 4B.2 |

- **Python (Windows):** tick **"Add python.exe to PATH"** on the first installer screen. On macOS
  and Linux, type `python3` wherever this manual says `python`.
- **PostgreSQL:** when the installer asks for a password for the `postgres` user, enter
  **`password`**. Keep the default port, **5432**. You can skip Stack Builder at the end.

After installing, **close and reopen** your terminal so it picks up the new programs.

---

## 3. Get the code

```bash
git clone https://gitlab.cs.usu.edu/fa26-cs3450-grp3/codepop.git
cd codepop
```

If GitLab says you don't have access, ask the CodePop team to add you to the project.

---

## 4A. Start three store nodes with Docker (Setup A)

Make sure Docker Desktop says **Engine running**. Then, from the `codepop` folder:

```bash
docker compose -f docker/compose.yaml up --build
```

The first start takes several minutes. Docker builds the backend, loads the test data into the
first store, and copies that data to the other two nodes so they all start the same. Later starts
take seconds. It's ready when you've seen **`Starting development server`** three times (once per
node). Leave this terminal running.

| Node | Plays | API page |
| --- | --- | --- |
| `store1` | CodePop Logan Main (Region C) | <http://localhost:8000/api/docs/> |
| `store2` | CodePop North Logan (Region C) | <http://localhost:8001/api/docs/> |
| `hubc` | Logan Supply Hub (Region C) | <http://localhost:8002/api/docs/> |

Each node has its own database, web server and background worker. The app talks to store 1.

**Check:** open <http://localhost:8000/api/docs/>. You should see the CodePop API page.

Now go to **section 5**. (`docker/README.md` has more detail on the Docker setup.)

---

## 4B. Start one node without Docker (Setup B)

Run these from the `codepop` folder.

**4B.1 Create a Python environment and install packages** (2–3 minutes):

```bash
python -m venv .venv
source .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements/dev.txt
```

Your prompt now starts with `(.venv)`. If you open a new terminal later, run the `source` line again
from the `codepop` folder.

**4B.2 Create the database** (once). Pick whichever is easier:

- **pgAdmin** (installed with PostgreSQL): open it, sign in with `password`, right-click
  **Databases → Create → Database…**, name it `codepop_database`, and click **Save**.
- **Command line:**

  ```bash
  psql -U postgres -c "CREATE DATABASE codepop_database;"
  ```

  Enter `password` when asked. If you see `psql: command not found` on Windows, use the full path
  instead (change `17` to your version):
  `"/c/Program Files/PostgreSQL/17/bin/psql" -U postgres -c "CREATE DATABASE codepop_database;"`

**4B.3 Configure, load the test data, and start the server:**

```bash
cd codepop_backend
cp .env.example .env
python manage.py reset_db --seed --yes      # about 30 seconds
python manage.py runserver 0.0.0.0:8000
```

`.env.example` already holds working settings. Only edit `.env` if your PostgreSQL password is not
`password` (change it in the `DATABASE_URL` line).

The seed command ends with `Seeded 7 regions, 7 hubs, 30 stores, 79 ingredients, 9 menu drinks.`
Messages like "The job queue is not reachable" are normal: the optional background-job service
(Redis) isn't running, and the app works without it.

**Check:** open <http://localhost:8000/api/docs/>. You should see the CodePop API page.
Leave this terminal running.

---

## 5. Start the app (both setups)

Open a **second** terminal in the `codepop` folder:

```bash
cd codepop
npm install           # 2–5 minutes the first time
npx expo start --web
```

The app opens in your browser at <http://localhost:8081>. The first load takes up to a minute while
Expo builds the app. Leave this terminal running too.

---

## 6. Test accounts

Every account's password is **`CodePop-dev-2026!`** (test data only). In Setup A the same accounts
exist on every node. Sign in with the person icon at the top right of the app.

| Username | Who it is | What to look at |
| --- | --- | --- |
| *(no sign-in)* | Guest customer | Ordering without an account |
| `customer` | Customer with saved preferences and a favorite | Preferences, favorites, order history |
| `manager.loganmain` | Manager of CodePop Logan Main (store 1) | Manager dashboard |
| `manager.northlogan` | Manager of CodePop North Logan (store 2) | Manager dashboard |
| `admin.logan` | Admin for CodePop Logan Main | Admin dashboard |
| `logistics.c` | Logistics manager for Region C | Supply dashboard |
| `repair.c` | Repair staff for Region C stores | Repair schedule |
| `superadmin` | Super admin, all stores | Super admin dashboard, data browser |

Every store has a manager named `manager.<town>` (for example `manager.provo`), and every region has
a logistics manager (`logistics.a` to `logistics.g`).

**Store hours** are real, in Mountain Time: Logan Main is open 6:00 AM to 1:00 AM, and most other
stores 7:00 AM to 10:00 PM. When a store is closed, **Start now** isn't offered at checkout; use
**Schedule a time** instead.

---

## 7. Guided tour

### A. Order as a guest (3 minutes)

1. On **Home**, press **Generate Drink**. When asked, **choose a store**. If your browser asks to
   use your location, allow it to see the closest stores first; if you block it, you get the full
   list. Choose **CodePop Logan Main**.
2. The AI makes a drink. Press **Add to cart**. (You can also use **Create Drink** to build one, or
   **Browse Menu**, where *Huckleberry Sprite* shows as unavailable at Logan Main on purpose.)
3. Open **Cart** in the bottom bar and continue to **Checkout**.
4. Choose **Start now** (or **Schedule a time** if the store is closed) and press
   **Place order and pay**.
5. On **Test checkout**, press **Pay (test card succeeds)**. (Try
   **Decline (test card fails)** on a second order to see a declined card.)
6. The order page shows the **pickup code** and a QR code. Press **Start my order**.

### B. Customer account (2 minutes)

1. Sign in as `customer`.
2. Open your account (top right). Try **Flavor preferences**: *Lavender* is marked as disliked, so
   the AI never puts it in this customer's drinks. Then try **Favorites** and **Order history**.
3. Press **Chat** in the bottom bar to try the support chatbot.

### C. Staff (3 minutes)

1. Sign out and sign in as `manager.loganmain`. Press **Staff tools** in the bottom bar to open the
   manager dashboard. Its panels start closed; tap a panel's title to open it.
2. Open **Orders and coolers**. Find the order you placed and started in part A and move it along:
   **Put in cooler …**, then **Handed to customer**.
3. **Each person sees only their own area.** `manager.loganmain` sees only Logan Main,
   `logistics.c` sees Region C's stores and hub, and `superadmin` sees everything. Sign in as each to
   compare. The server enforces this, not just the app.

### D. Stores syncing with each other (Setup A only, 5 minutes)

1. **A change reaches the other store within seconds.** Sign in to the app as `customer`, open
   **Browse Menu**, and press **♡ Save** on a drink. Then open store 2's data browser at
   <http://localhost:8001/admin/users/favoritedrink/> and sign in as `superadmin`. The new favorite
   is already there; it arrives in about 2 seconds. (Logins work the same way: a token from one
   store is accepted at the others.)
2. **A store goes offline and catches up.** In a third terminal, from the `codepop` folder:

   ```bash
   docker compose -f docker/compose.yaml stop store2 worker2     # North Logan goes offline
   ```

   Keep using the app (store 1) and save another favorite. Store 1 keeps working and holds North
   Logan's changes until it's back. Then bring North Logan back:

   ```bash
   docker compose -f docker/compose.yaml start store2 worker2
   docker compose -f docker/compose.yaml logs worker2 | grep "back online"
   ```

   Refresh store 2's favorites page: the change made while it was offline is there.
3. **Sync status at any time:**

   ```bash
   docker compose -f docker/compose.yaml exec store2 python manage.py sync_dev status
   ```

   This lists each other node, when it was last reached, and how many changes are still waiting.

### E. Behind the scenes (optional)

- **API page:** <http://localhost:8000/api/docs/> lists every endpoint and lets you try them.
- **Data browser:** <http://localhost:8000/admin/>, signed in as `superadmin`, shows every table.
  (Setup A: use ports 8001 and 8002 for the other nodes.)

---

## 8. Stopping, restarting, and starting over

**Stop:** press `Ctrl+C` in each terminal. For Setup A, then run
`docker compose -f docker/compose.yaml down` (your data is kept).

**Start again later:**

- App (both setups): `cd codepop/codepop`, then `npx expo start --web`.
- Setup A: from the `codepop` folder, `docker compose -f docker/compose.yaml up`.
- Setup B: `cd codepop`, then `source .venv/Scripts/activate` (macOS/Linux:
  `source .venv/bin/activate`), then `cd codepop_backend` and
  `python manage.py runserver 0.0.0.0:8000`.

**Reset all data to the starting test data** (deletes every change you made):

- Setup A: `docker compose -f docker/compose.yaml down -v`, then
  `docker compose -f docker/compose.yaml up --build`.
- Setup B: stop the backend, run `python manage.py reset_db --seed --yes`, and start it again.

---

## 9. Optional extras

These aren't needed to review the app.

- **Point the app at store 2 (Setup A):** create the file `codepop/codepop/.env.local` with one line,
  `EXPO_PUBLIC_API_URL=http://localhost:8001`, then stop Expo and run `npx expo start --web --clear`.
  Delete the file to go back to store 1.
- **On your own phone (Expo Go):** install or update **Expo Go** from your app store (it must
  support SDK 58). Your phone and computer must be on the same Wi-Fi network. Find your computer's
  local IP address (Windows: `ipconfig`, "IPv4 Address"; macOS: System Settings → Wi-Fi →
  Details). Put it in `codepop/codepop/.env.local`, for example
  `EXPO_PUBLIC_API_URL=http://192.168.1.50:8000`. Run `npx expo start --clear` and scan the QR code.
  On Windows, allow Python or Docker through the firewall when asked, or the phone can't reach the
  backend.
- **Android emulator:** with an emulator from Android Studio running, run `npx expo start` and press
  **`a`**. No other setup is needed.

---

## 10. Known limitations

- **The store label on Home can show an old open/closed status.** It shows the status from when you
  picked the store, so it can say "(closed now)" when the store is open, or the reverse. Checkout
  and the server always use the current hours. Choosing the store again refreshes the label.
- **Payments, push notifications and email are test versions.** No real cards or messages are used.
- **Several nodes need Docker.** Without Docker (Setup B) you run one store only.

---

## 11. Troubleshooting

| Problem | Fix |
| --- | --- |
| `failed to connect to the docker API` or `docker_engine` errors | Docker Desktop isn't running. Start it and wait for **Engine running**. If it won't start on Windows, run `wsl --update` in an administrator PowerShell, or turn on virtualization in your BIOS. If that's blocked on your computer, use Setup B. |
| Containers keep restarting, or errors after pulling new code (Setup A) | `docker compose -f docker/compose.yaml down -v`, then `up --build` again. |
| `port is already allocated` or `That port is already in use` (port 8000) | Something else is already using port 8000, often a backend from the other setup. Stop it with `Ctrl+C`, or close that terminal. |
| `python: command not found` (Windows) | Reinstall Python with **"Add python.exe to PATH"** ticked, then reopen Git Bash. On macOS/Linux, use `python3`. |
| `password authentication failed for user "postgres"` | Your PostgreSQL password isn't `password`. Edit `DATABASE_URL` in `codepop_backend/.env`, e.g. `postgres://postgres:YOURPASSWORD@127.0.0.1:5432/codepop_database`. |
| `database "codepop_database" does not exist` | Do step 4B.2. |
| `connection refused` on port 5432 | PostgreSQL isn't running. Windows: open **Services** and start `postgresql-x64-<version>`. |
| Expo says Node is too old, or `npm install` fails with engine errors | Install Node 22 LTS or newer, reopen the terminal, delete `codepop/node_modules`, and run `npm install` again. |
| `Unable to resolve …` when the app builds | Run `npm install` in the `codepop/codepop` folder. If Expo warns about package versions, run `npx expo install --fix`. Then restart with `npx expo start --web --clear`. |
| The app shows "Network request failed" or can't load stores | The backend isn't running. Check <http://localhost:8000/api/docs/>. In Setup B, start it with `0.0.0.0:8000` as shown. |
| Sign-in says the password is wrong | The password is `CodePop-dev-2026!` (capital C and P, ending in `!`). |
