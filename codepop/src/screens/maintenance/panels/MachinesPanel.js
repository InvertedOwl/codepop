// Manager dashboard panel: Machines. Owner: Dev E. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
//
// GetMachineStatuses for the caller's stores: each machine's status and whether it can fill orders.
// View only. Repair staff change statuses on the repair dashboard.
import React from 'react';
import { StyleSheet, View } from 'react-native';

import * as maintenanceApi from '../../../api/maintenance';
import Button from '../../../components/Button';
import { Muted } from '../../../components/Card';
import { EmptyState, ErrorBanner, Loading } from '../../../components/Feedback';
import { colors, spacing } from '../../../theme';
import { MachineFacts, useAutoRefresh, useLoad } from '../shared';

export default function MachinesPanel() {
  const list = useLoad(() => maintenanceApi.getMachineStatuses(), []);
  useAutoRefresh(list.reload);

  if (list.loading && !list.data) return <Loading label="Loading machines…" />;
  if (!list.data) return <ErrorBanner error={list.error} onRetry={list.reload} />;
  const machines = list.data.machines;
  if (!machines.length) {
    return <EmptyState title="No machines yet" message="Repair staff add machines on the repair dashboard." />;
  }
  const working = machines.filter((m) => m.canFillOrders).length;
  const manyStores = new Set(machines.map((m) => m.storeId)).size > 1;
  return (
    <View style={styles.wrap}>
      <ErrorBanner error={list.error} onRetry={list.reload} />
      <Muted>
        {working} of {machines.length} machine{machines.length === 1 ? '' : 's'} can fill orders. The most urgent are
        first.
      </Muted>
      {machines.map((machine) => (
        <View key={machine.id} style={styles.machine}>
          <MachineFacts machine={machine} showStore={manyStores} />
        </View>
      ))}
      <Button title="Refresh" variant="link" onPress={list.reload} loading={list.loading} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  machine: { paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
});
