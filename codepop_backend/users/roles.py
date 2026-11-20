"""Roles (LLD userTable.role) and what each one can see."""

ACCOUNT_USER = "account_user"
MANAGER = "manager"
LOGISTICS_MANAGER = "logistics_manager"
REPAIR_STAFF = "repair_staff"
ADMIN = "admin"
SUPER_ADMIN = "super_admin"

ROLE_CHOICES = [
    (ACCOUNT_USER, "Account user"),
    (MANAGER, "Manager"),
    (LOGISTICS_MANAGER, "Logistics manager"),
    (REPAIR_STAFF, "Repair staff"),
    (ADMIN, "Admin"),
    (SUPER_ADMIN, "Super admin"),
]

# Roles whose store scope comes from staffAssignment rows.
STORE_SCOPED_ROLES = {MANAGER, ADMIN, REPAIR_STAFF}
# Roles that cover exactly one store (LLD staff scope table under UpdateStaffAssignments).
SINGLE_STORE_ROLES = {MANAGER, ADMIN}
STAFF_ROLES = STORE_SCOPED_ROLES | {LOGISTICS_MANAGER, SUPER_ADMIN}

# Who may see and manage a store's orders (LLD GetOrderInfo / UpdateOrder: manager, admin, super_admin).
ORDER_STAFF_ROLES = {MANAGER, ADMIN, SUPER_ADMIN}
# Who may see sales analytics for a store (LLD GetPopularIngredients).
ANALYTICS_ROLES = {MANAGER, ADMIN, LOGISTICS_MANAGER, SUPER_ADMIN}

# "general_user" in the Requirements is not a role: it is an unauthenticated request.
