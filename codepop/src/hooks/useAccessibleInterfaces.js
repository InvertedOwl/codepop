// GetAccessibleInterfaces: which staff dashboards the signed-in account may open, and what each covers.
// This only decides which buttons and pages to show. The server still checks role and scope on every request.
import { useMemo } from 'react';

import { useAuth } from '../context/AuthContext';

// Every staff interface in the app. `route` is a screen name registered in a module's routes.js.
export const INTERFACES = {
  manager_dashboard: {
    route: 'ManagerDashboard',
    title: 'Manager dashboard',
    description: 'Orders, coolers, revenue, inventory, machines, alerts, and complaints for your store.',
  },
  admin_dashboard: {
    route: 'AdminDashboard',
    title: 'Admin dashboard',
    description: 'Everything on the manager dashboard, plus account search and staff accounts for your store.',
  },
  super_admin_dashboard: {
    route: 'SuperAdminDashboard',
    title: 'Super admin dashboard',
    description: 'Find any store and open its admin view. Register stores and hubs.',
  },
  repair_dashboard: {
    route: 'RepairDashboard',
    title: 'Repair schedule',
    description: 'Machine statuses, service deadlines, and maintenance imports for your assigned stores.',
  },
  supply_dashboard: {
    route: 'SupplyDashboard',
    title: 'Supply dashboard',
    description: 'Stock, shipments, supply schedules, usage imports, and forecasts for your region.',
  },
};

// The role table under GetAccessibleInterfaces in LowLevelDesign.md. account_user gets no staff interfaces.
const INTERFACES_BY_ROLE = {
  manager: ['manager_dashboard'],
  admin: ['admin_dashboard'],
  repair_staff: ['repair_dashboard'],
  logistics_manager: ['supply_dashboard'],
  super_admin: ['super_admin_dashboard', 'repair_dashboard', 'supply_dashboard'],
};

// Returns { interfaces, loading, error, reload }. Each interface is { key, route, title, description, covers }.
// `covers` is { stores: [{ id, name }], region: { id, name } | null } once loaded, or null while it is not known.
//
// TODO(Sprint 2): fetch usersApi.getAccessibleInterfaces() (Dev B, week 2) and take `covers` from its answer.
// Until then the list comes from the role alone and `covers` stays null. Pages show "not loaded yet" rather than
// guessing a store, because the LLD forbids falling back silently to a different store.
export function useAccessibleInterfaces() {
  const { user } = useAuth();
  const role = user?.role;
  return useMemo(() => {
    const keys = INTERFACES_BY_ROLE[role] || [];
    return {
      interfaces: keys.map((key) => ({ key, ...INTERFACES[key], covers: null })),
      loading: false,
      error: null,
      reload: () => {},
    };
  }, [role]);
}
