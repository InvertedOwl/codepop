"""Store scope: which stores a staff member may see (LLD: role + store scope come from the login token).

stores_for(user)        -> None (every store, super_admin) or a set of store ids
is_staff_for_store(...)  -> bool
"""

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
    scope = stores_for(user)
    return scope is None or store_id in scope
