// Admin Dashboard (LLD "Admin Dashboard"): the manager dashboard's panels plus account management.
// An admin sees their own store. A super admin opens it for one store from the Super Admin Dashboard
// (params { storeId, storeName }); the server still checks every request against the caller's own role.
import React from 'react';

import { Notice } from '../../components/Feedback';
import { PanelGrid, StaffPage } from '../../components/Dashboard';
import managerPanels from './managerPanels';
import AccountsPanel from './panels/AccountsPanel';

const PANELS = [{ key: 'accounts', title: 'Accounts', component: AccountsPanel }, ...managerPanels];

export default function AdminDashboardScreen({ navigation, route }) {
  const storeId = route?.params?.storeId;
  if (storeId) {
    const storeName = route.params.storeName || 'this store';
    // Panels get only the chosen store, and are rebuilt (key) when the store changes, so nothing from the
    // store viewed before is shown under the new store's name.
    const covers = { stores: [{ id: storeId, name: storeName }], region: null, allStores: false };
    return (
      <StaffPage interfaceKey="super_admin_dashboard" title={`Admin view: ${storeName}`} navigation={navigation}>
        <Notice>Viewing {storeName} as a super admin. Go back to return to the store list.</Notice>
        <PanelGrid key={storeId} panels={PANELS} covers={covers} />
      </StaffPage>
    );
  }
  return (
    <StaffPage interfaceKey="admin_dashboard" title="Admin dashboard" navigation={navigation}>
      {(covers) => <PanelGrid panels={PANELS} covers={covers} />}
    </StaffPage>
  );
}
