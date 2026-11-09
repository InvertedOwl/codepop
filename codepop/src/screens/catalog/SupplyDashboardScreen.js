// Supply Dashboard (LLD "Supply Dashboard"; the plan calls it the logistics dashboard). Owner: Dev D.
import React from 'react';

import { Card } from '../../components/Card';
import { PanelPlaceholder, StaffPage } from '../../components/Dashboard';

// TODO(Sprint 2): hub and store inventories, low-stock alerts, shipments, supply schedules,
// ImportSupplyUsageCSV with row/field errors, and the baseline forecast (GetSupplyForecast).
export default function SupplyDashboardScreen({ navigation }) {
  return (
    <StaffPage interfaceKey="supply_dashboard" title="Supply dashboard" navigation={navigation}>
      <Card>
        <PanelPlaceholder>Inventories, shipments, supply schedules, usage imports, and forecasts.</PanelPlaceholder>
      </Card>
    </StaffPage>
  );
}
