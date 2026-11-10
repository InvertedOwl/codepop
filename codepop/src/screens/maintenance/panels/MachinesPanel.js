// Manager dashboard panel: Machines. Owner: Dev E. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
import React from 'react';

import { PanelPlaceholder } from '../../../components/Dashboard';

// TODO(Sprint 2): machine status and shutdown state, view only. Repair updates stay on the repair dashboard.
export default function MachinesPanel() {
  return <PanelPlaceholder>Machine status for your store.</PanelPlaceholder>;
}
