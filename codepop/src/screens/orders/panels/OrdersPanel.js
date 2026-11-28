// Manager dashboard panel: Orders and coolers. Owner: Dev C. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
//
// GetStoreOrders: the cooler grid (each cooler full or empty, with how long its drink has waited), the active
// and scheduled orders, most urgent first, and past outcomes on request.
// UpdateOrder: staff put a finished order in a cooler, hand it over, or cancel an order that hasn't started.
// A super_admin may only cancel. Staff can also set up the device they're on as the store's cooler screen.
import { useNavigation } from '@react-navigation/native';
import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as ordersApi from '../../../api/orders';
import Button from '../../../components/Button';
import { Muted, Row, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import { useAuth } from '../../../context/AuthContext';
import { saveJSON } from '../../../utils/storage';
import { colors, spacing } from '../../../theme';
import { STATUS_LABELS, formatTime, money } from '../../../utils/format';
import { DEVICE_KEY } from '../CoolerScreen';
import { StorePicker, coveredStores, useLoad } from './shared';

const REFRESH_MS = 30000; // keeps cooler waiting times current
const PAST = ['picked_up', 'thrown_out', 'canceled'];
const CANCELABLE = ['scheduled', 'waiting_to_start'];

export default function OrdersPanel({ covers }) {
  const stores = coveredStores(covers);
  const [storeId, setStoreId] = useState(null);

  if (!stores.length) return <EmptyState title="No store assigned" message="Ask an admin to assign you to a store." />;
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
  const { user } = useAuth();
  const canChangeStatus = user?.role !== 'super_admin';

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
      <CoolerSetup store={store} />

      <SectionTitle>Active and scheduled orders</SectionTitle>
      {orders.length ? (
        orders.map((o) => (
          <OrderRow key={o.id} order={o}>
            <OrderActions order={o} coolers={coolers} canChangeStatus={canChangeStatus} onChanged={queue.reload} />
          </OrderRow>
        ))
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

// Why an order isn't paid yet: money still owed, or a payment the customer started but hasn't finished.
function paymentNote(payment) {
  if (payment.isPaidInFull) return null;
  if (Number(payment.amountOwed) > 0) return `owes ${money(payment.amountOwed)}`;
  return `waiting for the customer to finish paying ${money(payment.amountInProgress)}`;
}

// IssuePickupDevice: makes the device this is running on the store's cooler screen (VerifyPickupCode).
function CoolerSetup({ store }) {
  const navigation = useNavigation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const setUp = async () => {
    setBusy(true);
    setError(null);
    try {
      await saveJSON(DEVICE_KEY, await ordersApi.issuePickupDevice(store.id));
      navigation.navigate('Cooler');
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.actions}>
      <ErrorBanner error={error} />
      <Button
        title="Use this device as the cooler screen"
        variant="secondary"
        accessibilityHint={`Customers at ${store.name} enter their pickup codes on this device`}
        onPress={setUp}
        loading={busy}
      />
    </View>
  );
}

function OrderRow({ order, children }) {
  const when = order.scheduledReadyTime || order.createdAt;
  const items = order.items.map((i) => `${i.quantity} × ${i.drinkName}`).join(', ');
  const notes = [
    order.username || 'Guest',
    order.coolerNumber ? `cooler ${order.coolerNumber}` : null,
    paymentNote(order.payment),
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
      {children}
    </View>
  );
}

function OrderActions({ order, coolers, canChangeStatus, onChanged }) {
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [coolerId, setCoolerId] = useState(null);
  const [confirmingCancel, setConfirmingCancel] = useState(false);

  const change = async (status, extra = {}) => {
    setBusy(status);
    setError(null);
    try {
      await ordersApi.updateOrder(order.id, { status, ...extra });
      setConfirmingCancel(false);
      onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const empty = coolers.filter((c) => c.status === 'empty');
  const cooler = empty.find((c) => c.id === coolerId) || empty[0];
  const numbers = Object.fromEntries(empty.map((c) => [c.id, `Cooler ${c.coolerNumber}`]));
  let actions = null;

  if (order.status === 'in_progress' && canChangeStatus) {
    actions = cooler ? (
      <>
        <ChipRow options={empty.map((c) => c.id)} value={cooler.id} onChange={setCoolerId} format={(id) => numbers[id]} />
        <Button
          title={`Put in cooler ${cooler.coolerNumber}`}
          accessibilityHint="Marks the order ready and tells the customer which cooler it is in"
          onPress={() => change('ready', { coolerId: cooler.id })}
          loading={busy === 'ready'}
        />
      </>
    ) : (
      <Muted>No cooler is empty. Hand over or clear an order to free one.</Muted>
    );
  } else if (order.status === 'ready' && canChangeStatus) {
    actions = (
      <Button
        title="Handed to customer"
        variant="secondary"
        accessibilityHint="Marks the order picked up and frees its cooler"
        onPress={() => change('picked_up')}
        loading={busy === 'picked_up'}
      />
    );
  } else if (CANCELABLE.includes(order.status)) {
    actions = confirmingCancel ? (
      <>
        <Text>Cancel this order? Any payment is refunded to the customer.</Text>
        <View style={styles.buttons}>
          <Button title="Yes, cancel it" variant="danger" onPress={() => change('canceled')} loading={busy === 'canceled'} />
          <Button title="Keep it" variant="link" onPress={() => setConfirmingCancel(false)} />
        </View>
      </>
    ) : (
      <Button title="Cancel order" variant="secondary" onPress={() => setConfirmingCancel(true)} />
    );
  }
  if (!actions) return null;
  return (
    <View style={styles.actions}>
      <ErrorBanner error={error} />
      {actions}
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
  actions: { gap: spacing.xs, paddingTop: spacing.xs },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  strong: { fontWeight: '700', color: colors.text },
});
