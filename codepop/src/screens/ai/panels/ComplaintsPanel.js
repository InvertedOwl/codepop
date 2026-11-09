// Manager dashboard panel: Complaints. Owner: Dev F. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
import React from 'react';

import { PanelPlaceholder } from '../../../components/Dashboard';

// TODO(Sprint 2): GetSupportTickets and ResolveSupportTicket for the store.
export default function ComplaintsPanel() {
  return <PanelPlaceholder>Customer complaints and support tickets.</PanelPlaceholder>;
}
