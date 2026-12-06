#!/usr/bin/env python3
"""End-to-end regression checks across running CodePop nodes (Sprint 3 staging).

Drives the demo flow through the public API of three nodes (two Region C stores and the Region C hub)
and checks the Sprint 2 integration checklist items that can be tested from outside:

    nodes        every node answers, and they hold the same seeded stores and accounts
    login        a token from store 1 works at store 2 and the hub (global accounts, shared trust)
    sync         a customer's change at one store reaches the other nodes within 5 seconds, both ways
    order        order at store 1, pay (fake provider), start it; store 1's manager sees it; store 2 holds
                 the backup copy within 5 seconds; the customer's order history lists it at store 2
    scope        a manager can't read another store's orders; a customer can't read staff data
    csv          a bad maintenance CSV is rejected line by line and saves nothing
    outage       (with --outage) store 2 goes offline, store 1 keeps taking changes, and store 2 catches
                 up after it comes back

Uses only the Python standard library, so it runs on the host without the backend's packages:

    docker compose -f docker/compose.yaml up --build        # in one terminal, wait until it's ready
    python docker/regression.py                              # in another, from the repository root
    python docker/regression.py --outage                     # also stop and restart store 2
    python docker/regression.py --report regression.md      # also write the results as Markdown

Other setups (nodes without Docker) pass --store1/--store2/--hub URLs, and --stop-cmd/--start-cmd for the
outage check. Exit status is 0 when every check passes, 1 otherwise. The checks only add data (favorites,
an order, a rejected import); run `docker compose -f docker/compose.yaml down -v` to start clean.
"""

# ruff: noqa: UP017  (timezone.utc instead of datetime.UTC, so the script also runs on Python 3.10)
import argparse
import json
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

SYNC_LIMIT_SECONDS = 5.0  # Requirements: regional status updates synchronize within 5 seconds
API = "/api/v1"


# ------------------------------------------------------------------------------------------------
# HTTP
# ------------------------------------------------------------------------------------------------
class ApiError(Exception):
    def __init__(self, status, body):
        self.status, self.body = status, body
        code = body.get("error", {}).get("code") if isinstance(body, dict) else None
        super().__init__(f"HTTP {status}{f' ({code})' if code else ''}")


class Node:
    def __init__(self, name, url, timeout):
        self.name, self.url, self.timeout = name, url.rstrip("/"), timeout

    def call(self, method, path, body=None, token=None, query=None):
        url = self.url + API + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = raw[:200].decode(errors="replace")
            raise ApiError(exc.code, parsed) from None

    def get(self, path, **kw):
        return self.call("GET", path, **kw)

    def post(self, path, body=None, **kw):
        return self.call("POST", path, body=body, **kw)

    def patch(self, path, body=None, **kw):
        return self.call("PATCH", path, body=body, **kw)

    def delete(self, path, **kw):
        return self.call("DELETE", path, **kw)


def login(node, username, password):
    """Sign in and accept the account agreement if asked. Returns the token."""
    result = node.post("/auth/login/", {"usernameOrEmail": username, "password": password})
    token = result["token"]
    if result.get("agreementRequired"):
        version = node.get("/auth/agreement/")["currentVersion"]
        node.post("/auth/agreement/", {"version": version}, token=token)
    return token


def wait_until(condition, limit, interval=0.25):
    """Poll `condition()` until it is truthy or `limit` seconds pass. Returns (value, seconds)."""
    started = time.monotonic()
    while True:
        try:
            value = condition()
        except (ApiError, OSError):
            value = None
        elapsed = time.monotonic() - started
        if value or elapsed >= limit:
            return value, elapsed
        time.sleep(interval)


# ------------------------------------------------------------------------------------------------
# Results
# ------------------------------------------------------------------------------------------------
class Results:
    def __init__(self):
        self.rows = []  # (group, check, passed, detail)

    def record(self, group, check, passed, detail=""):
        self.rows.append((group, check, bool(passed), detail))
        mark = "PASS" if passed else "FAIL"
        print(f"  [{mark}] {check}" + (f"  ({detail})" if detail else ""), flush=True)
        return passed

    @property
    def failed(self):
        return [r for r in self.rows if not r[2]]

    def markdown(self, args):
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            "# CodePop regression results",
            "",
            f"Run {stamp} against store 1 `{args.store1}`, store 2 `{args.store2}`, hub `{args.hub}`.",
            f"**{len(self.rows) - len(self.failed)} of {len(self.rows)} checks passed.**",
            "",
            "| Area | Check | Result | Detail |",
            "| --- | --- | --- | --- |",
        ]
        for group, check, passed, detail in self.rows:
            lines.append(f"| {group} | {check} | {'Pass' if passed else '**Fail**'} | {detail} |")
        return "\n".join(lines) + "\n"


class Skip(Exception):
    """A check group can't run (a prerequisite failed); the reason is recorded as a failure."""


def group(results, name, func, *args):
    print(f"\n{name}", flush=True)
    try:
        func(results, name, *args)
    except Skip as exc:
        results.record(name, "group could not run", False, str(exc))
    except (ApiError, OSError, KeyError, ValueError) as exc:
        results.record(name, "unexpected error", False, f"{type(exc).__name__}: {exc}")


# ------------------------------------------------------------------------------------------------
# Checks
# ------------------------------------------------------------------------------------------------
class Context:
    """What earlier checks learned, for later ones."""

    def __init__(self, args):
        self.args = args
        self.store1 = Node("store 1", args.store1, args.timeout)
        self.store2 = Node("store 2", args.store2, args.timeout)
        self.hub = Node("hub", args.hub, args.timeout)
        self.nodes = [self.store1, self.store2, self.hub]
        self.stores = {}  # name -> store dict from GetNearbyStores
        self.customer = None  # token
        self.order = None


def check_nodes(results, name, ctx):
    listings = {}
    for node in ctx.nodes:
        try:
            stores = node.get("/stores/", query={"limit": 50})["stores"]
            listings[node.name] = {s["name"]: s for s in stores}
            results.record(name, f"{node.name} answers", True, f"{len(stores)} stores")
        except (ApiError, OSError) as exc:
            results.record(name, f"{node.name} answers", False, str(exc))
    if len(listings) < len(ctx.nodes):
        raise Skip("not every node answers; is the setup running?")
    names = [set(s) for s in listings.values()]
    results.record(name, "every node lists the same stores", all(n == names[0] for n in names[1:]))
    ctx.stores = listings["store 1"]
    for wanted in (ctx.args.store1_name, ctx.args.store2_name):
        if wanted not in ctx.stores:
            raise Skip(f"store {wanted!r} not found; pass --store1-name/--store2-name")


def check_login(results, name, ctx):
    ctx.customer = login(ctx.store1, ctx.args.customer, ctx.args.password)
    results.record(name, "customer signs in at store 1", True)
    for node in (ctx.store2, ctx.hub):
        me = node.get("/me/", token=ctx.customer)
        results.record(name, f"store 1's token works at {node.name}", me.get("username") == ctx.args.customer)


def _favorite_ids(node, token):
    return {d["id"] for d in node.get("/me/favorites/", token=token)["drinks"]}


def check_sync(results, name, ctx):
    if not ctx.customer:
        raise Skip("no customer login")
    store1 = ctx.stores[ctx.args.store1_name]
    menu = ctx.store1.get("/catalog/menu/", query={"storeId": store1["id"]})["drinks"]
    if not menu:
        raise Skip("store 1 has no menu drinks")
    drink = menu[0]["id"]
    token = ctx.customer
    if drink in _favorite_ids(ctx.store1, token):  # start from "not a favorite" so the change is visible
        ctx.store1.delete(f"/me/favorites/{drink}/", token=token)
        wait_until(lambda: drink not in _favorite_ids(ctx.store2, token), 15)

    ctx.store1.post("/me/favorites/", {"drinkId": drink}, token=token)
    for node in (ctx.store2, ctx.hub):
        found, seconds = wait_until(lambda node=node: drink in _favorite_ids(node, token), 15)
        results.record(
            name,
            f"favorite added at store 1 reaches {node.name} within {SYNC_LIMIT_SECONDS:g} s",
            found and seconds <= SYNC_LIMIT_SECONDS,
            f"{seconds:.1f} s" if found else "not there after 15 s",
        )

    ctx.store2.delete(f"/me/favorites/{drink}/", token=token)
    gone, seconds = wait_until(lambda: drink not in _favorite_ids(ctx.store1, token), 15)
    results.record(
        name,
        f"favorite removed at store 2 reaches store 1 within {SYNC_LIMIT_SECONDS:g} s",
        gone and seconds <= SYNC_LIMIT_SECONDS,
        f"{seconds:.1f} s" if gone else "still there after 15 s",
    )


def _scheduled_time(store):
    """A ready time 30 minutes after the store next opens (or from now, if it is open)."""
    base = datetime.now(timezone.utc)
    if not store.get("isOpenNow") and store.get("nextOpeningTime"):
        base = datetime.fromisoformat(store["nextOpeningTime"].replace("Z", "+00:00"))
    return (base + timedelta(minutes=30)).astimezone(timezone.utc).isoformat()


def check_order(results, name, ctx):
    if not ctx.customer:
        raise Skip("no customer login")
    store = ctx.stores[ctx.args.store1_name]
    store_id = store["id"]
    menu = ctx.store1.get("/catalog/menu/", query={"storeId": store_id})["drinks"]
    drink = next((d for d in menu if d.get("isAvailable", True)), None)
    if drink is None:
        raise Skip("no drink is in stock at store 1")
    body = {"storeId": store_id, "items": [{"drinkId": drink["id"], "quantity": 1}]}
    if store.get("isOpenNow"):
        body["startMethod"] = "start_button"
    else:
        body.update(startMethod="scheduled_time", scheduledReadyTime=_scheduled_time(store))
    order = ctx.store1.post("/orders/", body, token=ctx.customer)
    created = time.monotonic()
    ctx.order = order
    results.record(
        name,
        "customer places an order at store 1",
        order.get("status") in ("waiting_to_start", "scheduled"),
        f"{body['startMethod']}, total {order.get('totalPrice')}",
    )

    payment = ctx.store1.post(f"/orders/{order['id']}/payments/", {}, token=ctx.customer)
    processor_id = payment["payment"]["processorPaymentId"]
    paid = ctx.store1.post(f"/dev/fake-payments/{processor_id}/", {"outcome": "succeed"})
    results.record(name, "card payment succeeds (fake provider)", paid.get("isPaidInFull") is True)

    if body["startMethod"] == "start_button":
        started = ctx.store1.patch(f"/orders/{order['id']}/", {"status": "in_progress"}, token=ctx.customer)
        results.record(name, "paid order starts", started.get("status") == "in_progress")
    else:
        results.record(
            name,
            "store is closed, so the order is scheduled for later instead",
            True,
            f"ready at {body['scheduledReadyTime'][:16]} UTC",
        )

    manager = login(ctx.store1, ctx.args.manager1, ctx.args.password)
    listed = ctx.store1.get(f"/stores/{store_id}/orders/", token=manager, query={"limit": 100})["orders"]
    results.record(name, "store 1's manager sees the order", any(o["id"] == order["id"] for o in listed))

    copy, _ = wait_until(lambda: ctx.store2.get(f"/orders/{order['id']}/", token=ctx.customer), 15)
    seconds = time.monotonic() - created  # counted from when the order was placed, not from this check
    results.record(
        name,
        f"store 2 holds the order's backup copy within {SYNC_LIMIT_SECONDS:g} s",
        bool(copy) and seconds <= SYNC_LIMIT_SECONDS,
        f"there {seconds:.1f} s after the order was placed" if copy else "not there after 15 s",
    )
    history = ctx.store2.get("/me/orders/", token=ctx.customer)
    results.record(
        name, "order history at store 2 lists it", any(o["id"] == order["id"] for o in history.get("orders", []))
    )


def _refused(func):
    try:
        func()
    except ApiError as exc:
        return exc.status in (401, 403, 404), f"HTTP {exc.status}"
    return False, "allowed"


def check_scope(results, name, ctx):
    store2_id = ctx.stores[ctx.args.store2_name]["id"]
    store1_id = ctx.stores[ctx.args.store1_name]["id"]
    manager = login(ctx.store1, ctx.args.manager1, ctx.args.password)
    refused, detail = _refused(lambda: ctx.store1.get(f"/stores/{store2_id}/orders/", token=manager))
    results.record(name, "store 1's manager can't read store 2's orders", refused, detail)
    if ctx.customer:
        refused, detail = _refused(lambda: ctx.store1.get(f"/stores/{store1_id}/orders/", token=ctx.customer))
        results.record(name, "a customer can't read a store's order list", refused, detail)
    refused, detail = _refused(lambda: ctx.store1.get(f"/stores/{store1_id}/orders/"))
    results.record(name, "signed-out requests for staff data are refused", refused, detail)


def check_csv(results, name, ctx):
    repair = login(ctx.store1, ctx.args.repair, ctx.args.password)
    content = "\n".join(
        [
            "store_address,machine_type,operational_date,status_date,status",
            "1 Nowhere Rd, Nowhere,soda_dispenser,2026-01-01,2026-11-01 08:00,normal",
            f"{ctx.args.csv_store_address},not_a_machine,2026-01-01,2026-11-01 08:00,normal",
            f"{ctx.args.csv_store_address},soda_dispenser,not-a-date,2026-11-01 08:00,normal",
        ]
    )
    try:
        result = ctx.store1.post(
            "/maintenance/imports/", {"fileName": "regression.csv", "content": content}, token=repair
        )
    except ApiError as exc:  # some setups answer the whole-file rejection with 400
        result = exc.body if isinstance(exc.body, dict) else {}
        result = result.get("error", {}).get("details", result)
    errors = result.get("errors", []) if isinstance(result, dict) else []
    lines = sorted({e.get("line") for e in errors if isinstance(e, dict)})
    results.record(name, "each bad line is reported with its line number", lines[:3] == [2, 3, 4], f"lines {lines}")
    results.record(
        name, "a file with errors saves nothing", result.get("rowsWritten", 0) == 0, f"status {result.get('status')}"
    )


def _run(command):
    print(f"    $ {command}", flush=True)
    subprocess.run(shlex.split(command), check=True)


def check_outage(results, name, ctx):
    if not ctx.customer:
        raise Skip("no customer login")
    store1 = ctx.stores[ctx.args.store1_name]
    menu = ctx.store1.get("/catalog/menu/", query={"storeId": store1["id"]})["drinks"]
    drink = menu[-1]["id"]
    token = ctx.customer
    if drink in _favorite_ids(ctx.store1, token):
        ctx.store1.delete(f"/me/favorites/{drink}/", token=token)
        wait_until(lambda: drink not in _favorite_ids(ctx.store2, token), 15)

    _run(ctx.args.stop_cmd)
    try:
        down, _ = wait_until(lambda: not _answers(ctx.store2), 20)
        results.record(name, "store 2 is offline", down)
        ctx.store1.post("/me/favorites/", {"drinkId": drink}, token=token)
        results.record(
            name, "store 1 keeps taking changes while store 2 is offline", drink in _favorite_ids(ctx.store1, token)
        )
        time.sleep(ctx.args.outage_seconds)
    finally:
        _run(ctx.args.start_cmd)
    back, seconds = wait_until(lambda: _answers(ctx.store2), 120, interval=1)
    results.record(name, "store 2 comes back", back, f"{seconds:.0f} s")
    caught_up, seconds = wait_until(lambda: drink in _favorite_ids(ctx.store2, token), 60, interval=0.5)
    results.record(
        name,
        "store 2 catches up on the change it missed",
        caught_up,
        f"{seconds:.1f} s after it answered" if caught_up else "not after 60 s",
    )
    ctx.store1.delete(f"/me/favorites/{drink}/", token=token)  # leave the account as it was


def _answers(node):
    try:
        node.get("/stores/", query={"limit": 1})
        return True
    except (ApiError, OSError):
        return False


# ------------------------------------------------------------------------------------------------
def main(argv=None):
    compose = "docker compose -f docker/compose.yaml"
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--store1", default="http://localhost:8000", help="store 1's base URL")
    parser.add_argument("--store2", default="http://localhost:8001", help="store 2's base URL")
    parser.add_argument("--hub", default="http://localhost:8002", help="the hub's base URL")
    parser.add_argument("--store1-name", default="CodePop Logan Main")
    parser.add_argument("--store2-name", default="CodePop North Logan")
    parser.add_argument("--csv-store-address", default="50 N Main St, Logan, UT", help="store 1's address")
    parser.add_argument("--customer", default="customer")
    parser.add_argument("--manager1", default="manager.loganmain")
    parser.add_argument("--repair", default="repair.c")
    parser.add_argument("--password", default="CodePop-dev-2026!", help="the seed password (SEED_PASSWORD)")
    parser.add_argument("--timeout", type=float, default=15.0, help="seconds to wait for one request")
    parser.add_argument("--outage", action="store_true", help="also stop store 2, then start it again")
    parser.add_argument("--outage-seconds", type=float, default=20.0, help="how long store 2 stays offline")
    parser.add_argument("--stop-cmd", default=f"{compose} stop store2 worker2")
    parser.add_argument("--start-cmd", default=f"{compose} start store2 worker2")
    parser.add_argument("--report", help="also write the results to this Markdown file")
    args = parser.parse_args(argv)

    ctx, results = Context(args), Results()
    group(results, "Nodes", check_nodes, ctx)
    if not results.failed:
        group(results, "Login", check_login, ctx)
        group(results, "Sync", check_sync, ctx)
        group(results, "Order", check_order, ctx)
        group(results, "Scope", check_scope, ctx)
        group(results, "CSV", check_csv, ctx)
        if args.outage:
            group(results, "Outage", check_outage, ctx)

    passed = len(results.rows) - len(results.failed)
    print(f"\n{passed} of {len(results.rows)} checks passed.")
    for g, check, _, detail in results.failed:
        print(f"  FAILED  {g}: {check}" + (f" ({detail})" if detail else ""))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as file:
            file.write(results.markdown(args))
        print(f"Results written to {args.report}")
    return 0 if not results.failed else 1


if __name__ == "__main__":
    sys.exit(main())
