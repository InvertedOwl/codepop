// Admin dashboard panel: Accounts. Owner: Dev B. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
import React from 'react';

import { PanelPlaceholder } from '../../../components/Dashboard';

// TODO(Sprint 2): account search, then edit, freeze or unfreeze, remove, or create a manager account (EditUser, SetUserFrozen, DeleteUser, UpdateStaffAssignments).
export default function AccountsPanel() {
  return <PanelPlaceholder>Account search and staff accounts.</PanelPlaceholder>;
}
