// Signed-in users: orders from the server. Guests: orders saved on this device, plus lookup by code.
import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';
import { Pressable, StyleSheet } from 'react-native';

import * as ordersApi from '../../api/orders';
import Button from '../../components/Button';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import { useAuth } from '../../context/AuthContext';
import { colors } from '../../theme';
import { STATUS_LABELS, formatTime, money } from '../../utils/format';
import { KEYS, loadJSON } from '../../utils/storage';

export default function MyOrdersScreen({ navigation }) {
  const { isSignedIn } = useAuth();
  const [orders, setOrders] = useState(null);
  const [unreachable, setUnreachable] = useState(0);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      if (isSignedIn) {
        // GetOrderHistory asks each store the user has used; a store that can't be reached is skipped.
        const history = await ordersApi.getMyOrders();
        setOrders(history.orders);
        setUnreachable(history.unreachableStoreIds?.length || 0);
      } else {
        setOrders(await loadJSON(KEYS.guestOrders, []));
        setUnreachable(0);
      }
    } catch (err) {
      setError(err);
    }
  }, [isSignedIn]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  return (
    <Screen onRefresh={load} refreshing={false}>
      <SectionTitle>{isSignedIn ? 'My orders' : 'Orders on this device'}</SectionTitle>
      <ErrorBanner error={error} onRetry={load} />
      {unreachable && !error ? (
        <Notice>
          {unreachable === 1 ? 'One store' : `${unreachable} stores`} couldn't be reached, so some orders may be
          missing. Pull down to try again.
        </Notice>
      ) : null}
      {!orders && !error ? <Loading /> : null}
      {orders && !orders.length ? (
        <EmptyState
          title="No orders yet"
          action={<Button title="Start a drink" onPress={() => navigation.navigate('Home')} />}
        />
      ) : null}
      {(orders || []).map((o) => (
        <Pressable
          key={o.id}
          accessibilityRole="button"
          onPress={() => navigation.navigate('OrderDetail', { orderId: o.id, pickupCode: o.pickupCode })}
        >
          <Card>
            <Row>
              <Text style={styles.name}>{o.storeName}</Text>
              {o.totalPrice ? <Text style={styles.name}>{money(o.totalPrice)}</Text> : null}
            </Row>
            <Muted>
              {formatTime(o.createdAt)} · code {o.pickupCode}
              {o.status ? ` · ${STATUS_LABELS[o.status]}` : ''}
            </Muted>
            {needsPayment(o) ? <Text style={styles.alert}>Payment not finished. Open the order to pay.</Text> : null}
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}

// Orders the customer can still pay for but hasn't finished paying. Guest orders saved on the device carry no
// payment details, so they show this once opened.
function needsPayment(order) {
  return ['scheduled', 'waiting_to_start'].includes(order.status) && order.payment?.isPaidInFull === false;
}

const styles = StyleSheet.create({
  name: { fontWeight: '700', color: colors.text, flexShrink: 1 },
  alert: { fontWeight: '700', color: colors.pinkDark },
});
