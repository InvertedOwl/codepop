// Manager dashboard panel: Alerts. Owner: Dev F. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
import React from 'react';

import { PanelPlaceholder } from '../../../components/Dashboard';

// TODO(Sprint 2): the store's notifications (low stock, machine warnings, coolers). Selecting one opens its record.
export default function AlertsPanel() {
  return <PanelPlaceholder>Low-stock, machine, and order alerts.</PanelPlaceholder>;
}
