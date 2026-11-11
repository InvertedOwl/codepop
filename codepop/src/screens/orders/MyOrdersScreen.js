// Signed-in users: orders from the server. Guests: orders saved on this device, plus lookup by code.
import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';
import { Pressable, StyleSheet } from 'react-native';

import * as ordersApi from '../../api/orders';
import Button from '../../components/Button';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { EmptyState, ErrorBanner, Loading } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import { useAuth } from '../../context/AuthContext';
import { colors } from '../../theme';
import { STATUS_LABELS, formatTime, money } from '../../utils/format';
import { KEYS, loadJSON } from '../../utils/storage';

export default function MyOrdersScreen({ navigation }) {
  const { isSignedIn } = useAuth();
  const [orders, setOrders] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      if (isSignedIn) setOrders((await ordersApi.getMyOrders()).orders);
      else setOrders(await loadJSON(KEYS.guestOrders, []));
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
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  name: { fontWeight: '700', color: colors.text, flexShrink: 1 },
});
