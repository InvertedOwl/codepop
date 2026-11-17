// A list of shipments with their status, route, date, and items. `actions(shipment)` renders the
// buttons each viewer may use (confirm arrival, send, cancel). Owner: Dev D.
import React from 'react';
import { StyleSheet, View } from 'react-native';

import { Muted } from '../../../components/Card';
import { Text } from '../../../components/Text';
import { colors, radius, spacing } from '../../../theme';
import { Badge, SHIPMENT_STATUS, qty, shortDate, shortDateTime } from './shared';

const TONE = { planned: 'neutral', in_transit: 'warning', delivered: 'success', canceled: 'neutral' };

export default function ShipmentList({ shipments, actions }) {
  return (
    <View style={styles.list}>
      {shipments.map((s) => {
        const source = s.supplyHubName || s.localSupplierName;
        return (
          <View key={s.id} style={styles.item} accessible={false}>
            <View style={styles.header}>
              <Badge tone={TONE[s.status]}>{SHIPMENT_STATUS[s.status] || s.status}</Badge>
              <Text style={styles.route}>
                {source} → {s.storeName}
              </Text>
            </View>
            <Muted>
              {s.status === 'delivered'
                ? `Delivered ${shortDateTime(s.deliveredAt)}`
                : `${s.status === 'canceled' ? 'Was due' : 'Due'} ${shortDate(s.scheduledDate)}`}
              {s.localSupplierName ? ' · local supplier' : ''}
            </Muted>
            <Text style={styles.items}>{s.items.map((i) => `${i.name} ${qty(i.quantity, i.unit)}`).join(', ')}</Text>
            {actions ? <View style={styles.actions}>{actions(s)}</View> : null}
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  list: { gap: spacing.sm },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: spacing.xs },
  header: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, flexWrap: 'wrap' },
  route: { fontWeight: '700', color: colors.text },
  items: { color: colors.text },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, marginTop: spacing.xs },
});
