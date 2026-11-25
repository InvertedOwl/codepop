// Manager dashboard panel: Alerts. Owner: Dev F. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
//
// LLD Manager Dashboard "Alerts": the signed-in staff member's notifications (low stock, machine warnings,
// complaints, orders), newest first, with the unread count. Unread alerts say "New" in words, not only by color.
// An alert about an order opens that order (LLD: "Selecting an alert opens its record"); stock and machine alerts
// point at the Inventory and Machines panels on the same dashboard.
import { useNavigation } from '@react-navigation/native';
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as notificationsApi from '../../../api/notifications';
import Button from '../../../components/Button';
import { Muted } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import { colors, radius, spacing } from '../../../theme';
import { StoreFilter, coveredStores, useLoad, when } from './shared';

const PAGE = 20;
const FILTERS = {
  all: { label: 'All', types: null },
  low_stock: { label: 'Low stock', types: ['low_stock'] },
  machine_warning: { label: 'Machines', types: ['machine_warning'] },
  other: { label: 'Complaints and other', types: ['other', 'order_update', 'pickup_reminder', 'promotional'] },
};
// Where a stock or machine alert's record is: those records live in other panels on this dashboard.
const RECORD_HINTS = {
  low_stock: 'See the Inventory panel for this stock.',
  machine_warning: 'See the Machines panel for this machine.',
};
const TYPE_LABELS = {
  low_stock: 'Low stock',
  machine_warning: 'Machine',
  order_update: 'Order',
  pickup_reminder: 'Pickup',
  promotional: 'Promotion',
  other: 'Notice',
};

export default function AlertsPanel({ covers }) {
  const stores = coveredStores(covers);
  const [storeId, setStoreId] = useState(null);
  const [filter, setFilter] = useState('all');
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [older, setOlder] = useState([]); // pages loaded with "Show older"
  const [action, setAction] = useState({ busy: null, error: null, done: null });

  const query = { storeId: storeId || undefined, types: FILTERS[filter].types, unreadOnly, limit: PAGE };
  const page = useLoad(() => notificationsApi.getNotifications(query), [storeId, filter, unreadOnly]);
  const changeFilter = (setter) => (value) => {
    setOlder([]);
    setter(value);
  };

  if (page.loading && !page.data) return <Loading label="Loading alerts…" />;
  if (page.error && !page.data) return <ErrorBanner error={page.error} onRetry={page.reload} />;

  const items = [...page.data.notifications, ...older];
  const unread = page.data.unreadCount;
  const lastPageFull = (older.length ? older.length % PAGE === 0 : page.data.notifications.length === PAGE) && items.length;

  const reloadAll = () => {
    setOlder([]);
    page.reload();
  };

  const markRead = async (ids, all = false) => {
    setAction({ busy: all ? 'all' : ids[0], error: null, done: null });
    try {
      const result = await notificationsApi.markNotificationRead(all ? { all: true } : { notificationIds: ids });
      setAction({ busy: null, error: null, done: all ? `Marked ${result.markedCount} as read.` : null });
      reloadAll();
    } catch (error) {
      setAction({ busy: null, error, done: null });
    }
  };

  const showOlder = async () => {
    setAction({ busy: 'older', error: null, done: null });
    try {
      const next = await notificationsApi.getNotifications({ ...query, before: items[items.length - 1].createdAt });
      setOlder((rows) => [...rows, ...next.notifications]);
      setAction({ busy: null, error: null, done: null });
    } catch (error) {
      setAction({ busy: null, error, done: null });
    }
  };

  return (
    <View style={styles.wrap}>
      <StoreFilter stores={stores} value={storeId} onChange={changeFilter(setStoreId)} />
      <ChipRow
        options={Object.keys(FILTERS)}
        value={filter}
        onChange={changeFilter(setFilter)}
        format={(key) => FILTERS[key].label}
      />
      <View style={styles.row}>
        <Text style={styles.count} accessibilityLiveRegion="polite">
          {unread === 0 ? 'No unread alerts' : `${unread} unread`}
        </Text>
        <Button
          title={unreadOnly ? 'Show all' : 'Show unread only'}
          variant="link"
          onPress={() => changeFilter(setUnreadOnly)(!unreadOnly)}
        />
        {unread > 0 ? (
          <Button
            title="Mark all read"
            variant="secondary"
            onPress={() => markRead([], true)}
            loading={action.busy === 'all'}
          />
        ) : null}
      </View>
      {action.done ? <Notice tone="success">{action.done}</Notice> : null}
      <ErrorBanner error={action.error || page.error} onRetry={page.error ? page.reload : undefined} />

      {!items.length ? (
        <EmptyState
          title={unreadOnly ? 'No unread alerts' : 'No alerts'}
          message="Low-stock, machine, and complaint alerts for your stores show up here."
        />
      ) : (
        <View accessibilityRole="list" style={styles.list}>
          {items.map((n) => (
            <AlertRow
              key={n.id}
              alert={n}
              storeName={stores.length > 1 ? stores.find((s) => s.id === n.storeId)?.name : null}
              onMarkRead={() => markRead([n.id])}
              busy={action.busy === n.id}
            />
          ))}
        </View>
      )}
      {lastPageFull ? (
        <Button title="Show older" variant="link" onPress={showOlder} loading={action.busy === 'older'} />
      ) : null}
    </View>
  );
}

function AlertRow({ alert, storeName, onMarkRead, busy }) {
  const navigation = useNavigation();
  const label = TYPE_LABELS[alert.type] || 'Notice';
  const openOrder = () => {
    if (!alert.isRead) onMarkRead();
    navigation.navigate('OrderDetail', { orderId: alert.orderId });
  };
  return (
    <View
      style={[styles.item, !alert.isRead && styles.unread]}
      accessibilityLabel={`${alert.isRead ? '' : 'New. '}${label}. ${alert.message} Sent ${when(alert.createdAt)}.`}
    >
      <View style={styles.itemHeader}>
        <Text style={styles.type}>
          {alert.isRead ? '' : 'New · '}
          {label}
          {storeName ? ` · ${storeName}` : ''}
        </Text>
        <Muted>{when(alert.createdAt)}</Muted>
      </View>
      <Text style={styles.message}>{alert.message}</Text>
      {RECORD_HINTS[alert.type] && !alert.orderId ? <Muted>{RECORD_HINTS[alert.type]}</Muted> : null}
      <View style={styles.links}>
        {alert.orderId ? (
          <Button
            title="Open order"
            variant="link"
            onPress={openOrder}
            accessibilityLabel={`Open the order this ${label.toLowerCase()} alert is about`}
          />
        ) : null}
        {!alert.isRead ? (
          <Button
            title="Mark read"
            variant="link"
            onPress={onMarkRead}
            loading={busy}
            accessibilityLabel={`Mark ${label.toLowerCase()} alert as read`}
          />
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, flexWrap: 'wrap' },
  count: { fontWeight: '700', color: colors.text },
  list: { gap: spacing.sm },
  item: {
    borderRadius: radius.md,
    padding: spacing.sm,
    gap: spacing.xs,
    backgroundColor: colors.surface,
    borderLeftWidth: 4,
    borderLeftColor: 'transparent',
  },
  unread: { borderLeftColor: colors.pink },
  itemHeader: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.xs },
  type: { fontWeight: '700', color: colors.text },
  message: { color: colors.text },
  links: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
});
