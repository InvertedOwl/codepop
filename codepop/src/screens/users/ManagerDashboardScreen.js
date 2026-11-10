// Manager Dashboard (LLD "Manager Dashboard"): a shell of panels, each built by its owner (see managerPanels.js).
import React from 'react';

import { PanelGrid, StaffPage } from '../../components/Dashboard';
import managerPanels from './managerPanels';

export default function ManagerDashboardScreen({ navigation }) {
  return (
    <StaffPage interfaceKey="manager_dashboard" title="Manager dashboard" navigation={navigation}>
      {(covers) => <PanelGrid panels={managerPanels} covers={covers} />}
    </StaffPage>
  );
}
