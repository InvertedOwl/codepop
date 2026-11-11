// Admin Dashboard (LLD "Admin Dashboard"): the manager dashboard's panels plus account management.
import React from 'react';

import { PanelGrid, StaffPage } from '../../components/Dashboard';
import managerPanels from './managerPanels';
import AccountsPanel from './panels/AccountsPanel';

const PANELS = [{ key: 'accounts', title: 'Accounts', component: AccountsPanel }, ...managerPanels];

export default function AdminDashboardScreen({ navigation }) {
  return (
    <StaffPage interfaceKey="admin_dashboard" title="Admin dashboard" navigation={navigation}>
      {(covers) => <PanelGrid panels={PANELS} covers={covers} />}
    </StaffPage>
  );
}
