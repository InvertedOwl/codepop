# CodePop regression results

Run 2026-12-05 21:46 UTC against store 1 `http://localhost:8000`, store 2 `http://localhost:8001`, hub `http://localhost:8002`.
**25 of 25 checks passed.**

| Area | Check | Result | Detail |
| --- | --- | --- | --- |
| Nodes | store 1 answers | Pass | 30 stores |
| Nodes | store 2 answers | Pass | 30 stores |
| Nodes | hub answers | Pass | 30 stores |
| Nodes | every node lists the same stores | Pass |  |
| Login | customer signs in at store 1 | Pass |  |
| Login | store 1's token works at store 2 | Pass |  |
| Login | store 1's token works at hub | Pass |  |
| Sync | favorite added at store 1 reaches store 2 within 5 s | Pass | 0.6 s |
| Sync | favorite added at store 1 reaches hub within 5 s | Pass | 0.0 s |
| Sync | favorite removed at store 2 reaches store 1 within 5 s | Pass | 0.6 s |
| Order | customer places an order at store 1 | Pass | start_button, total 4.56 |
| Order | card payment succeeds (fake provider) | Pass |  |
| Order | paid order starts | Pass |  |
| Order | store 1's manager sees the order | Pass |  |
| Order | store 2 holds the order's backup copy within 5 s | Pass | there 1.5 s after the order was placed |
| Order | order history at store 2 lists it | Pass |  |
| Scope | store 1's manager can't read store 2's orders | Pass | HTTP 404 |
| Scope | a customer can't read a store's order list | Pass | HTTP 403 |
| Scope | signed-out requests for staff data are refused | Pass | HTTP 401 |
| CSV | each bad line is reported with its line number | Pass | lines [2, 3, 4] |
| CSV | a file with errors saves nothing | Pass | status failed |
| Outage | store 2 is offline | Pass |  |
| Outage | store 1 keeps taking changes while store 2 is offline | Pass |  |
| Outage | store 2 comes back | Pass | 8 s |
| Outage | store 2 catches up on the change it missed | Pass | 0.0 s after it answered |
