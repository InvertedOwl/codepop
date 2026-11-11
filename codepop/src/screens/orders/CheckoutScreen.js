// Requirements "Order Time": start now (only while the store is open long enough) or schedule a
// ready time when the store is open. Then CreateOrder -> StartCardPayment.
// TODO(Sprint 2): "geolocation" start method (start when the customer is 500 yards away).
import React, { useEffect, useMemo, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as ordersApi from '../../api/orders';
import Button from '../../components/Button';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { Chip } from '../../components/Choice';
import { ErrorBanner, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import StoreBar from '../../components/StoreBar';
import { Text } from '../../components/Text';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useSelectedStore } from '../../context/StoreContext';
import { startPayment } from '../../payments/checkout';
import { colors, spacing } from '../../theme';
import { formatTime, money } from '../../utils/format';
import { scheduleSlots } from '../../utils/hours';
import { KEYS, loadJSON, saveJSON } from '../../utils/storage';

export default function CheckoutScreen({ navigation }) {
  const { lines, estimatedSubtotal, clear } = useCart();
  const { store, refreshStore } = useSelectedStore();
  const { isSignedIn } = useAuth();
  const [timing, setTiming] = useState('now');
  const [slot, setSlot] = useState(null);
  const [showAllSlots, setShowAllSlots] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    refreshStore().catch(() => {});
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const slots = useMemo(() => (store ? scheduleSlots(store) : []), [store]);
  useEffect(() => {
    if (store && !store.isOpenNow) setTiming('later');
  }, [store]);

  const placeOrder = async () => {
    if (timing === 'later' && !slot) {
      setError('Pick a time for your order to be ready.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const order = await ordersApi.createOrder({
        storeId: store.id,
        items: lines.map((l) => ({ drinkId: l.drink.id, quantity: l.quantity })),
        startMethod: timing === 'now' ? 'start_button' : 'scheduled_time',
        scheduledReadyTime: timing === 'later' ? slot.toISOString() : undefined,
      });
      clear();
      if (!isSignedIn) {
        const saved = await loadJSON(KEYS.guestOrders, []);
        const entry = { id: order.id, pickupCode: order.pickupCode, storeName: order.storeName, createdAt: order.createdAt };
        await saveJSON(KEYS.guestOrders, [entry, ...saved].slice(0, 20));
      }
      const next = await startPayment(order).catch((err) => ({ next: 'OrderDetail', notice: err.message }));
      navigation.reset({
        index: 1,
        routes: [
          { name: 'Home' },
          { name: next.next, params: { orderId: order.id, pickupCode: order.pickupCode, payment: next.payment, notice: next.notice } },
        ],
      });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  if (!store) return null;
  const visibleSlots = showAllSlots ? slots : slots.slice(0, 12);

  return (
    <Screen
      footer={
        <View style={styles.footer}>
          <ErrorBanner error={error} />
          <Row>
            <Text style={styles.total}>Estimated subtotal</Text>
            <Text style={styles.total}>{money(estimatedSubtotal)}</Text>
          </Row>
          <Muted>Tax and the final total are calculated by the store when you place the order.</Muted>
          <Button title="Place order and pay" onPress={placeOrder} loading={busy} disabled={!lines.length} />
        </View>
      }
    >
      <StoreBar />
      <SectionTitle>When should it be ready?</SectionTitle>
      <Card>
        <Chip
          label="Start now"
          note={store.isOpenNow ? 'You’ll press Start when you’re on your way.' : 'This store is closed right now.'}
          selected={timing === 'now'}
          disabled={!store.isOpenNow}
          onPress={() => setTiming('now')}
        />
        <Chip label="Schedule a time" selected={timing === 'later'} onPress={() => setTiming('later')} />
        {timing === 'later' ? (
          slots.length ? (
            <View style={styles.slots}>
              {visibleSlots.map((s) => (
                <Chip
                  key={s.toISOString()}
                  label={formatTime(s.toISOString(), store.timeZone)}
                  selected={slot?.getTime() === s.getTime()}
                  onPress={() => setSlot(s)}
                />
              ))}
              {slots.length > visibleSlots.length ? (
                <Button title="Show later times" variant="link" onPress={() => setShowAllSlots(true)} />
              ) : null}
            </View>
          ) : (
            <Notice>This store isn’t open in the next 24 hours. Try another store.</Notice>
          )
        ) : null}
        <Muted>Times are in the store’s local time.</Muted>
      </Card>
      <Notice>
        After you pay you’ll get a pickup code. Enter it at the store’s pickup cooler; no one needs to hand you your drink.
      </Notice>
    </Screen>
  );
}

const styles = StyleSheet.create({
  footer: { gap: spacing.sm },
  total: { fontSize: 18, fontWeight: '700', color: colors.text },
  slots: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
});
