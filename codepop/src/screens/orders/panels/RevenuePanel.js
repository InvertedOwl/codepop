// Manager dashboard panel: Revenue and expenses. Owner: Dev C. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
import React from 'react';

import { PanelPlaceholder } from '../../../components/Dashboard';

// TODO(Sprint 2): revenue functions, storeExpense, and GetOrderStats (wait and pickup times). Show $0 revenue apart from a load failure.
export default function RevenuePanel() {
  return <PanelPlaceholder>Revenue, expenses, and wait and pickup times.</PanelPlaceholder>;
}
