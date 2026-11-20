"""Store scope: which stores a staff member may see (LLD: role + store scope come from the login token).

stores_for(user)        -> None (every store, super_admin) or a set of store ids
is_staff_for_store(...)  -> bool

Who to notify about a store (contract used by Orders, Inventory, Maintenance, Notifications):
managers_for(store), admins_for(store), repair_staff_for(store) -> QuerySet of active Users
"""

import uuid

from . import roles
from .models import Store, User


def stores_for(user: User | None):
    """Store ids a staff user covers. None means every store. Customers and guests cover none."""
    if user is None or not user.is_authenticated:
        return set()
    if user.role == roles.SUPER_ADMIN:
        return None
    if user.role in roles.STORE_SCOPED_ROLES:
        return set(user.staff_assignments.values_list("store_id", flat=True))
    if user.role == roles.LOGISTICS_MANAGER and user.region_id:
        return set(Store.objects.filter(region_id=user.region_id).values_list("id", flat=True))
    return set()


def is_staff_for_store(user: User | None, store_id) -> bool:
    """Whether `user` covers the store. `store_id` may be a UUID or its string; anything else is no store."""
    scope = stores_for(user)
    if scope is None:
        return True
    try:
        return uuid.UUID(str(store_id)) in scope
    except ValueError:
        return False


def _staff_of(store, role):
    """Active (not deleted, not frozen) users with `role` assigned to `store` (a Store or its id)."""
    store_id = getattr(store, "id", store)
    return User.objects.filter(
        role=role, staff_assignments__store_id=store_id, deleted_at__isnull=True, is_frozen=False
    ).distinct()


def managers_for(store):
    """The store's managers (LLD: low stock, overdue service, complaints, failing refunds)."""
    return _staff_of(store, roles.MANAGER)


def admins_for(store):
    """The store's admins (LLD CheckForecastedShortages: 'managers and admins')."""
    return _staff_of(store, roles.ADMIN)


def repair_staff_for(store):
    """The store's repair staff (LLD SendMaintenanceAlerts, EnforceStatusShutdowns)."""
    return _staff_of(store, roles.REPAIR_STAFF)
