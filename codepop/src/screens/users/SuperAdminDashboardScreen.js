// Super Admin Dashboard (LLD "Super Admin Dashboard"). Owner: Dev B.
import React from 'react';

import { Card } from '../../components/Card';
import { PanelPlaceholder, StaffPage } from '../../components/Dashboard';

// TODO(Sprint 2): searchable store list (name, location, region) that opens the admin dashboard for the
// selected store; RegisterStore, UpdateStore, RegisterSupplyHub; RevokeNodeKey with the store named in the confirm.
export default function SuperAdminDashboardScreen({ navigation }) {
  return (
    <StaffPage interfaceKey="super_admin_dashboard" title="Super admin dashboard" navigation={navigation}>
      <Card>
        <PanelPlaceholder>Store search, store and hub registration, and key revocation.</PanelPlaceholder>
      </Card>
    </StaffPage>
  );
}
