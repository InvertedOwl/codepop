// Manager dashboard panel: Inventory, supply requests, shipments. Owner: Dev D. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
import React from 'react';

import { PanelPlaceholder } from '../../../components/Dashboard';

// TODO(Sprint 2): stock with threshold and last update (sortable), RequestSupplies, and in-transit shipments with a confirm-arrival control.
export default function InventoryPanel() {
  return <PanelPlaceholder>Stock levels, supply requests, and incoming shipments.</PanelPlaceholder>;
}
