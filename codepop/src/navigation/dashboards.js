// Staff dashboards (LLD "Navigation and access"). The navigation bar shows a button for each
// dashboard the signed-in user's role has. Hiding a button is not authorization: the server checks
// the role and store scope on every request.
//
// TODO(Sprint 2): build each dashboard as its own screen, register it in RootNavigator, and point
// its `route` here at it. Until then they all open the StaffHome placeholder.

export const DASHBOARDS = {
  manager: {
    key: 'manager',
    title: 'Manager dashboard',
    icon: 'view-dashboard',
    route: 'StaffHome',
    description:
      'Revenue, inventory levels, machine status, active and past orders, cooler occupancy, wait and ' +
      'pickup times, alerts, and supply requests for your store.',
  },
  admin: {
    key: 'admin',
    title: 'Admin dashboard',
    icon: 'shield-account',
    route: 'StaffHome',
    description: 'Everything on the manager dashboard, plus account search and account management for your store.',
  },
  super_admin: {
    key: 'super_admin',
    title: 'Super admin dashboard',
    icon: 'shield-crown',
    route: 'StaffHome',
    description:
      "Every store in the country: search stores, open a store's admin view, and register stores and " +
      'hubs or revoke their keys.',
  },
  repair: {
    key: 'repair',
    title: 'Repair schedule dashboard',
    icon: 'wrench',
    route: 'StaffHome',
    description:
      'Machine repairs by priority across your assigned stores, with status updates, CSV import, and ' +
      'route planning.',
  },
  supply: {
    key: 'supply',
    title: 'Supply dashboard',
    icon: 'truck',
    route: 'StaffHome',
    description:
      "Your region's hub and store inventories, low-stock alerts, shipments, supply schedules, usage " +
      'forecasts, and delivery routing.',
  },
};

// Which dashboards each role gets (LLD role table). A super admin reaches every store's admin view
// through the super admin dashboard rather than getting every staff button.
const DASHBOARDS_BY_ROLE = {
  manager: ['manager'],
  admin: ['admin'],
  super_admin: ['super_admin'],
  repair_staff: ['repair'],
  logistics_manager: ['supply'],
};

export function dashboardsFor(role) {
  return (DASHBOARDS_BY_ROLE[role] || []).map((key) => DASHBOARDS[key]);
}
