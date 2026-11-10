// Manager dashboard panel: Orders and coolers. Owner: Dev C. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
import React from 'react';

import { PanelPlaceholder } from '../../../components/Dashboard';

// TODO(Sprint 2): GetStoreOrders with active and scheduled orders first, past outcomes, and occupied coolers with waiting time.
export default function OrdersPanel() {
  return <PanelPlaceholder>Active and scheduled orders, past outcomes, and occupied coolers.</PanelPlaceholder>;
}
