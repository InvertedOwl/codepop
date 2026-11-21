// GetAccessibleInterfaces: which staff dashboards the signed-in account may open, and what each covers.
// This only decides which buttons and pages to show. The server still checks role and scope on every request.
import { useCallback, useEffect, useMemo, useState } from 'react';

import * as usersApi from '../api/users';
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

// The role table under GetAccessibleInterfaces in LowLevelDesign.md, used only to show the right buttons while
// the server's answer loads (or if it fails). account_user gets no staff interfaces.
const INTERFACES_BY_ROLE = {
  manager: ['manager_dashboard'],
  admin: ['admin_dashboard'],
  repair_staff: ['repair_dashboard'],
  logistics_manager: ['supply_dashboard'],
  super_admin: ['super_admin_dashboard', 'repair_dashboard', 'supply_dashboard'],
};

// Every screen's nav bar uses this hook, so one request is shared per signed-in account. `reload` asks again.
let shared = { account: null, promise: null };

function fetchInterfaces(account, force) {
  if (force || shared.account !== account || !shared.promise) {
    const promise = usersApi.getAccessibleInterfaces().catch((err) => {
      if (shared.promise === promise) shared = { account: null, promise: null }; // try again next time
      throw err;
    });
    shared = { account, promise };
  }
  return shared.promise;
}

function withDetails(entries) {
  return entries
    .filter(({ key }) => INTERFACES[key]) // a dashboard this version of the app doesn't have yet
    .map(({ key, covers }) => ({ key, ...INTERFACES[key], covers }));
}

// Returns { interfaces, loading, error, reload }. Each interface is { key, route, title, description, covers }.
// `covers` is { stores: [{ id, name }], region: { id, name } | null, allStores } from the server, or null while
// it is not known (still loading, or the request failed). Pages show "not loaded yet" rather than guessing a
// store, because the LLD forbids falling back silently to a different store.
export function useAccessibleInterfaces() {
  const { user } = useAuth();
  const role = user?.role;
  // Staff only: a customer account has no staff interfaces, so it never needs to ask.
  const account = user && INTERFACES_BY_ROLE[role] ? `${user.id}:${role}` : null;
  const [state, setState] = useState({ account: null, entries: null, error: null });

  const load = useCallback(
    async (force = false) => {
      if (!account) return;
      setState((s) => ({ ...s, account, error: null, ...(force ? { entries: null } : {}) }));
      try {
        const res = await fetchInterfaces(account, force);
        setState({ account, entries: res.interfaces, error: null });
      } catch (err) {
        setState({ account, entries: null, error: err });
      }
    },
    [account],
  );

  useEffect(() => {
    load();
  }, [load]);

  const reload = useCallback(() => load(true), [load]);

  return useMemo(() => {
    if (!account) return { interfaces: [], loading: false, error: null, reload };
    const current = state.account === account;
    if (current && state.entries) {
      return { interfaces: withDetails(state.entries), loading: false, error: null, reload };
    }
    const error = current ? state.error : null;
    const fromRole = INTERFACES_BY_ROLE[role].map((key) => ({ key, covers: null }));
    return { interfaces: withDetails(fromRole), loading: !error, error, reload };
  }, [account, role, state, reload]);
}
