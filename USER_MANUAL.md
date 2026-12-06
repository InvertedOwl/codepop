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

**Test logins (all accounts use the same password: `CodePop-dev-2026!`)**

| Sign in as | To try |
| --- | --- |
| *(nobody: just use the app)* | Ordering as a guest |
| `customer` | A customer account with preferences, favorites and order history |
| `manager.loganmain` | The manager dashboard for CodePop Logan Main |
| `superadmin` | Everything, including the data browser |

Section 6 lists every test account. Stuck? See **Troubleshooting** (section 11) and
**Contact and support** (section 12).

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

Clone the repository with **one** of these commands. Both get the same code.

**SSH (recommended if you already use SSH with USU's GitLab):** no password prompts.

```bash
git clone git@gitlab.cs.usu.edu:fa26-cs3450-grp3/codepop.git
```

This needs an SSH key on your GitLab profile (**gitlab.cs.usu.edu → your avatar → Edit profile →
SSH Keys**). Check it with `ssh -T git@gitlab.cs.usu.edu`; it should answer "Welcome to GitLab".

**HTTPS:** works without an SSH key.

```bash
git clone https://gitlab.cs.usu.edu/fa26-cs3450-grp3/codepop.git
```

Git asks for your USU GitLab username and password (or a personal access token). On Windows, Git
Credential Manager offers to remember them.

Then go into the new folder:

```bash
cd codepop
```

This is the **repository folder**. Every command in this manual starts from it unless it says
otherwise. If GitLab says you don't have access, ask the CodePop team to add you to the project.

---

## 4A. Start three store nodes with Docker (Setup A)

Make sure Docker Desktop says **Engine running**. Then, from the repository folder:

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

Run these from the repository folder.

**4B.1 Create a Python environment and install packages** (2–3 minutes):

```bash
python -m venv .venv
source .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements/dev.txt
```

Your prompt now starts with `(.venv)`. If you open a new terminal later, run the `source` line again
from the repository folder.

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

Open a **second** terminal in the repository folder:

```bash
cd codepop            # the app's folder inside the repository
npm install           # 2–5 minutes the first time
npx expo start --web
```

The app opens in your browser at <http://localhost:8081>. The first load takes up to a minute while
Expo builds the app. Leave this terminal running too.

### Finding your way around

Some buttons are icons without words. This is what they do:

<img src="docs/user-manual/01-app-layout.png" width="300" alt="Home screen with the logo, sign-in button and bottom bar icons labeled">
<img src="docs/user-manual/11-staff-dashboard.png" width="300" alt="Bottom bar for a staff member, with the staff dashboard icon on the right labeled">

| Icon | Where | What it does |
| --- | --- | --- |
| **CodePop** logo | Top left | Back to Home |
| Person | Top right | **Sign in**; once signed in, **your account** |
| House | Bottom bar | Home |
| Cup | Bottom bar | **Order a drink**: build your own drink, the menu, or the AI drink |
| Cart | Bottom bar | Your cart (a number shows how many drinks are in it) |
| Speech bubble | Bottom bar | **Chat** with the support assistant |
| Squares | Bottom bar, far right | Staff dashboard (only shows for staff accounts) |

The pictures in this manual are from a phone-sized browser window. On a wider window the layout is
the same.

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

**Sign in as:** nobody. If you're signed in, open your account (top right) and press **Sign out**.

1. On **Home**, press **Generate Drink**. When asked, press **Choose a store**. If your browser asks
   to use your location, allow it to see the closest stores first; if you block it, you get the
   full list. Choose **CodePop Logan Main**.
2. The AI makes a drink. Press **Add to cart** (or **Try another** for a different drink). You can
   also use **Create Drink** to build one, or **Browse Menu**.

   <img src="docs/user-manual/02-choose-store.png" width="260" alt="Choose a store, with CodePop Logan Main highlighted">
   <img src="docs/user-manual/03-ai-drink.png" width="260" alt="AI drink screen with Add to cart and Try another highlighted">

3. Open the **Cart** (bottom bar) and press **Checkout**.
4. Choose **Start now** (or **Schedule a time** if the store is closed) and press
   **Place order and pay**.

   <img src="docs/user-manual/04-cart.png" width="260" alt="Cart with the Checkout button highlighted">
   <img src="docs/user-manual/05-checkout.png" width="260" alt="Checkout with Start now, Schedule a time and Place order and pay highlighted">

5. On **Test checkout**, press **Pay (test card succeeds)**. (Try
   **Decline (test card fails)** on a second order to see a declined card.)
6. The order page shows the **pickup code** and a QR code. Press **Start my order**.

   <img src="docs/user-manual/06-test-checkout.png" width="260" alt="Test checkout with Pay (test card succeeds) highlighted">
   <img src="docs/user-manual/07-order.png" width="260" alt="Order page with the pickup code, QR code and Start my order highlighted">

### B. Customer account (3 minutes)

**Sign in as:** `customer`, password `CodePop-dev-2026!` (person icon, top right).

1. Open your account (person icon, top right).
2. Press **Flavor preferences**: *Lavender* is marked as disliked, so the AI never puts it in this
   customer's drinks. Then try **Favorites** and **Order history**. Order history lists the
   customer's orders from **every** store they've used, and says so if a store can't be reached.
3. Go Home and press **Browse Menu**. *Huckleberry Sprite* is unavailable at Logan Main on purpose.
   Press **♡ Save** on a drink to make it a favorite.

   <img src="docs/user-manual/08-sign-in.png" width="260" alt="Sign in screen with the customer username and password filled in">
   <img src="docs/user-manual/09-account.png" width="260" alt="Account screen with Flavor preferences, Favorites, Order history and Sign out highlighted">
   <img src="docs/user-manual/10-menu.png" width="260" alt="Menu with a Save button and the unavailable Huckleberry Sprite highlighted">

4. **Get help with an order:** open an order from **Order history** and press
   **Get help with this order** (or use **Chat** in the bottom bar). Describe a problem, such as a
   wrong drink. The assistant can offer a refund or remake request, which the store's manager
   reviews in the **Refund requests** panel.

### C. Staff (3 minutes)

**Sign in as:** `manager.loganmain`, password `CodePop-dev-2026!`. (Sign out of `customer` first:
person icon, then **Sign out**.)

1. Press the **staff dashboard** icon (squares, far right of the bottom bar) to open the manager
   dashboard. Its panels start closed; tap a panel's title to open it.
2. Open **Orders and coolers**. Find the order you placed and started in part A and move it along:
   **Put in cooler …**, then **Handed to customer**.

   <img src="docs/user-manual/12-manager-dashboard.png" width="260" alt="Manager dashboard with the Orders and coolers panel title highlighted">
   <img src="docs/user-manual/13-manager-orders.png" width="260" alt="Orders and coolers panel with the Put in cooler button highlighted">

3. **Each person sees only their own area.** Sign in as each of these (same password) to compare:
   `manager.loganmain` sees only Logan Main, `logistics.c` sees Region C's stores and hub, and
   `superadmin` sees everything. The server enforces this, not just the app.

### D. Stores syncing with each other (Setup A only, 5 minutes)

**Sign in as:** `customer` in the app, and `superadmin` in store 2's data browser (both use
password `CodePop-dev-2026!`).

1. **A change reaches the other store within seconds.** In the app (store 1), open **Browse Menu**
   and press **♡ Save** on a drink. Then open store 2's data browser at
   <http://localhost:8001/admin/users/favoritedrink/> and sign in as `superadmin`. The new favorite
   is already there; it arrives in about 2 seconds. (Logins work the same way: a token from one
   store is accepted at the others.)
2. **A store goes offline and catches up.** In a third terminal, from the repository folder:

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

**Sign in as:** `superadmin`, password `CodePop-dev-2026!`, for the data browser.

- **API page:** <http://localhost:8000/api/docs/> lists every endpoint and lets you try them.
- **Data browser:** <http://localhost:8000/admin/> shows every table. (Setup A: use ports 8001 and
  8002 for the other nodes.)

---

## 8. Stopping, restarting, and starting over

**Stop:** press `Ctrl+C` in each terminal. For Setup A, then run
`docker compose -f docker/compose.yaml down` (your data is kept).

**Start again later** (from the repository folder):

- App (both setups): `cd codepop`, then `npx expo start --web`.
- Setup A: `docker compose -f docker/compose.yaml up`.
- Setup B: `source .venv/Scripts/activate` (macOS/Linux: `source .venv/bin/activate`), then
  `cd codepop_backend` and `python manage.py runserver 0.0.0.0:8000`.

**Reset all data to the starting test data** (deletes every change you made):

- Setup A: `docker compose -f docker/compose.yaml down -v`, then
  `docker compose -f docker/compose.yaml up --build`.
- Setup B: stop the backend, run `python manage.py reset_db --seed --yes` in `codepop_backend`, and
  start it again.

---

## 9. Optional extras

These aren't needed to review the app. `codepop/.env.local` below means the file `.env.local` in the
app's folder (`codepop` inside the repository folder); create it with any text editor.

- **Point the app at store 2 (Setup A):** put one line in `codepop/.env.local`:
  `EXPO_PUBLIC_API_URL=http://localhost:8001`. Stop Expo and run `npx expo start --web --clear`.
  Delete the file to go back to store 1.
- **On your own phone (Expo Go):** install or update **Expo Go** from your app store (it must
  support SDK 58). Your phone and computer must be on the same Wi-Fi network. Find your computer's
  local IP address (Windows: `ipconfig`, "IPv4 Address"; macOS: System Settings → Wi-Fi →
  Details). Put it in `codepop/.env.local`, for example
  `EXPO_PUBLIC_API_URL=http://192.168.1.50:8000`. Run `npx expo start --clear` and scan the QR code.
  On Windows, allow Python or Docker through the firewall when asked, or the phone can't reach the
  backend.
- **Android emulator:** with an emulator from Android Studio running, run `npx expo start` and press
  **`a`**. No other setup is needed.

---

## 10. Known limitations

- **Payments, push notifications and email are test versions.** No real cards or messages are used.
- **Several nodes need Docker.** Without Docker (Setup B) you run one store only.

---

## 11. Troubleshooting

| Problem | Fix |
| --- | --- |
| `Permission denied (publickey)` when cloning with SSH | Your SSH key isn't on your GitLab profile, or you have none. Use the HTTPS command instead (section 3). |
| `failed to connect to the docker API` or `docker_engine` errors | Docker Desktop isn't running. Start it and wait for **Engine running**. If it won't start on Windows, run `wsl --update` in an administrator PowerShell, or turn on virtualization in your BIOS. If that's blocked on your computer, use Setup B. |
| Containers keep restarting, or errors after pulling new code (Setup A) | `docker compose -f docker/compose.yaml down -v`, then `up --build` again. |
| `port is already allocated` or `That port is already in use` (port 8000) | Something else is already using port 8000, often a backend from the other setup. Stop it with `Ctrl+C`, or close that terminal. |
| `python: command not found` (Windows) | Reinstall Python with **"Add python.exe to PATH"** ticked, then reopen Git Bash. On macOS/Linux, use `python3`. |
| `password authentication failed for user "postgres"` | Your PostgreSQL password isn't `password`. Edit `DATABASE_URL` in `codepop_backend/.env`, e.g. `postgres://postgres:YOURPASSWORD@127.0.0.1:5432/codepop_database`. |
| `database "codepop_database" does not exist` | Do step 4B.2. |
| `connection refused` on port 5432 | PostgreSQL isn't running. Windows: open **Services** and start `postgresql-x64-<version>`. |
| Expo says Node is too old, or `npm install` fails with engine errors | Install Node 22 LTS or newer, reopen the terminal, delete the `codepop/node_modules` folder, and run `npm install` again. |
| `Unable to resolve …` when the app builds | Run `npm install` in the app's folder (`codepop`). If Expo warns about package versions, run `npx expo install --fix`. Then restart with `npx expo start --web --clear`. |
| The app shows "Network request failed" or can't load stores | The backend isn't running. Check <http://localhost:8000/api/docs/>. In Setup B, start it with `0.0.0.0:8000` as shown. |
| "The store's machines can't make drinks right now." | The store has no working machine (staff can mark machines down). Choose another store (for example **CodePop North Logan**), or reset the data (section 8). |
| Sign-in says the password is wrong | The password is `CodePop-dev-2026!` (capital C and P, ending in `!`). |

---

## 12. Contact and support

> **These contact details are placeholders.** The address and page below are examples for this class
> project; nobody receives mail there yet.

| Contact | Details (placeholder) |
| --- | --- |
| Email | `support@codepop.example` |
| Support page | `https://support.codepop.example` |
| Hours | Monday to Friday, 9:00 AM to 5:00 PM Mountain Time |

When you write, include:

- which setup you used (A or B) and your operating system,
- the section and step number in this manual,
- the exact error message, or a screenshot.

**Help inside the app:** press **Chat** in the bottom bar, or **Get help with this order** on an order
page, to reach the support assistant (a test version that runs on your computer).

**Reviewing CodePop for CS 3450?** Contact the CodePop 4 team directly through the Canvas course (Fall 2026 CS-3450-001 course -> People -> Groups -> CodePop 4), or through
the team's GitLab project.

