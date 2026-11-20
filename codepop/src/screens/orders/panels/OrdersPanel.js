// Manager dashboard panel: Orders and coolers. Owner: Dev C. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
//
// GetStoreOrders: the cooler grid (each cooler full or empty, with how long its drink has waited), the active
// and scheduled orders, most urgent first, and past outcomes on request.
import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as ordersApi from '../../../api/orders';
import Button from '../../../components/Button';
import { Muted, Row, SectionTitle } from '../../../components/Card';
import { EmptyState, ErrorBanner, Loading } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import { colors, spacing } from '../../../theme';
import { STATUS_LABELS, formatTime, money } from '../../../utils/format';
import { StorePicker, useLoad, useStaffStores } from './shared';

const REFRESH_MS = 30000; // keeps cooler waiting times current
const PAST = ['picked_up', 'thrown_out', 'canceled'];

export default function OrdersPanel({ covers }) {
  const { stores, error, loading, reload } = useStaffStores(covers);
  const [storeId, setStoreId] = useState(null);

  if (loading && !stores) return <Loading label="Loading your stores…" />;
  if (error) return <ErrorBanner error={error} onRetry={reload} />;
  if (!stores?.length) return <EmptyState title="No store assigned" message="Ask an admin to assign you to a store." />;
  const store = stores.find((s) => s.id === storeId) || stores[0];
  return (
    <View style={styles.wrap}>
      <StorePicker stores={stores} value={store.id} onChange={setStoreId} />
      <StoreOrders key={store.id} store={store} />
    </View>
  );
}

function StoreOrders({ store }) {
  const queue = useLoad(() => ordersApi.getStoreOrders(store.id), [store.id]);
  const [showPast, setShowPast] = useState(false);

  useEffect(() => {
    const timer = setInterval(queue.reload, REFRESH_MS);
    return () => clearInterval(timer);
  }, [queue.reload]);

  if (queue.loading && !queue.data) return <Loading label="Loading orders…" />;
  if (!queue.data) return <ErrorBanner error={queue.error} onRetry={queue.reload} />;
  const { orders, coolers } = queue.data;
  return (
    <View style={styles.wrap}>
      <ErrorBanner error={queue.error} onRetry={queue.reload} />
      <SectionTitle>Coolers</SectionTitle>
      {coolers.length ? <CoolerGrid coolers={coolers} /> : <Muted>This store has no pickup coolers set up.</Muted>}

      <SectionTitle>Active and scheduled orders</SectionTitle>
      {orders.length ? (
        orders.map((o) => <OrderRow key={o.id} order={o} />)
      ) : (
        <Muted>No orders are waiting. New orders show up here.</Muted>
      )}
      <Button title="Refresh" variant="link" onPress={queue.reload} loading={queue.loading} />

      {showPast ? (
        <PastOrders store={store} />
      ) : (
        <Button title="Show past orders" variant="secondary" onPress={() => setShowPast(true)} />
      )}
    </View>
  );
}

function CoolerGrid({ coolers }) {
  return (
    <View style={styles.grid}>
      {coolers.map((c) => {
        const label =
          c.status === 'in_use' ? `Full · ${c.waitingMinutes} min` : c.status === 'empty' ? 'Empty' : 'Out of service';
        return (
          <View
            key={c.id}
            style={[styles.cooler, c.status === 'in_use' && styles.coolerFull]}
            accessibilityLabel={`Cooler ${c.coolerNumber}: ${label}`}
          >
            <Text style={styles.strong}>Cooler {c.coolerNumber}</Text>
            <Text>{label}</Text>
          </View>
        );
      })}
    </View>
  );
}

function OrderRow({ order }) {
  const when = order.scheduledReadyTime || order.createdAt;
  const items = order.items.map((i) => `${i.quantity} × ${i.drinkName}`).join(', ');
  const notes = [
    order.username || 'Guest',
    order.coolerNumber ? `cooler ${order.coolerNumber}` : null,
    order.payment.isPaidInFull ? null : `owes ${money(order.payment.amountOwed)}`,
    order.isOnHold ? 'on hold: refund requested' : null,
    order.originalOrderId ? 'free remake' : null,
  ].filter(Boolean);
  return (
    <View style={styles.order}>
      <Row>
        <Text style={styles.strong}>{STATUS_LABELS[order.status] || order.status}</Text>
        <Text>
          {order.scheduledReadyTime ? 'Ready by ' : 'Placed '}
          {formatTime(when)}
        </Text>
      </Row>
      <Text>{items}</Text>
      <Muted>{notes.join(' · ')}</Muted>
    </View>
  );
}

function PastOrders({ store }) {
  const past = useLoad(() => ordersApi.getStoreOrders(store.id, { statuses: PAST, limit: 20 }), [store.id]);
  return (
    <View style={styles.wrap}>
      <SectionTitle>Past orders</SectionTitle>
      {past.loading && !past.data ? <Loading label="Loading past orders…" /> : null}
      <ErrorBanner error={past.error} onRetry={past.reload} />
      {past.data && !past.data.orders.length ? <Muted>No finished orders yet.</Muted> : null}
      {past.data?.orders.map((o) => <OrderRow key={o.id} order={o} />)}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  cooler: {
    minWidth: 110,
    padding: spacing.sm,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: colors.border,
  },
  coolerFull: { borderWidth: 2, borderColor: colors.pinkDark },
  order: { gap: 2, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  strong: { fontWeight: '700', color: colors.text },
});
