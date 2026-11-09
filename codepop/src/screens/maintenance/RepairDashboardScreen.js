// Repair Schedule Dashboard (LLD "Repair Schedule Dashboard"). Owner: Dev E.
import React from 'react';

import { Card } from '../../components/Card';
import { PanelPlaceholder, StaffPage } from '../../components/Dashboard';

// TODO(Sprint 2): priority list with filters, machine detail and history, status updates and scheduling,
// ImportMaintenanceCSV with row/field errors. Route optimization (PlanRepairRoute) is Sprint 3.
export default function RepairDashboardScreen({ navigation }) {
  return (
    <StaffPage interfaceKey="repair_dashboard" title="Repair schedule" navigation={navigation}>
      <Card>
        <PanelPlaceholder>Machine priorities, service deadlines, and maintenance imports.</PanelPlaceholder>
      </Card>
    </StaffPage>
  );
}
