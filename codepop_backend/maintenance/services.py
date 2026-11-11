"""Machine Maintenance Module services (LLD > Machine Maintenance Module). Owned by Dev E.

Contract for other apps:
    store_can_fill_orders(store_id) -> bool   (used by orders._start_order)
"""


def store_can_fill_orders(store_id) -> bool:
    """True if the store has at least one active machine whose status lets it fill orders and that
    is not shut down (LLD UpdateOrder step 4, machine status rules).

    Phase 0 stub: there is no machine table yet, so every store can fill orders.
    """
    # TODO(Sprint 2, Dev E): check the machine table.
    return True
