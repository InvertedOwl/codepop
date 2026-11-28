// GetOrderInfo + UpdateOrder: the confirmation page (pickup code, status, pay/start/cancel).
import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';

import * as ordersApi from '../../api/orders';
import Button from '../../components/Button';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import { useAuth } from '../../context/AuthContext';
import { startPayment } from '../../payments/checkout';
import { colors, fonts, spacing } from '../../theme';
import { STATUS_LABELS, formatTime, money } from '../../utils/format';
import LocationStart from './LocationStart';

// While the screen is open, check for status changes this often. Push notifications (Dev F) will tell the
// phone sooner, but the screen still has to show the change.
const REFRESH_MS = 15000;
const LIVE_STATUSES = ['scheduled', 'waiting_to_start', 'in_progress', 'ready'];
const FINISHED_STATUSES = ['picked_up', 'thrown_out', 'canceled'];

export default function OrderDetailScreen({ navigation, route }) {
  const { orderId, pickupCode, notice: initialNotice } = route.params;
  const { user } = useAuth();
  const [order, setOrder] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(initialNotice || null);
  const [busy, setBusy] = useState(null);

  const load = useCallback(async () => {
    try {
      setOrder(await ordersApi.getOrderInfo(orderId, pickupCode));
      setError(null);
    } catch (err) {
      setError(err);
    }
  }, [orderId, pickupCode]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const live = LIVE_STATUSES.includes(order?.status);
  useFocusEffect(
    useCallback(() => {
      if (!live) return undefined;
      const timer = setInterval(load, REFRESH_MS);
      return () => clearInterval(timer);
    }, [live, load]),
  );

  const act = async (label, fn) => {
    setBusy(label);
    setError(null);
    try {
      await fn();
      await load();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const onLocationStart = useCallback(() => {
    setNotice('You’re close, so the store started making your drinks!');
    load();
  }, [load]);

  const update = (status, message) =>
    act(status, async () => {
      setOrder(await ordersApi.updateOrder(orderId, { status, pickupCode }));
      setNotice(message);
    });

  const pay = () =>
    act('pay', async () => {
      const next = await startPayment(order);
      if (next.next === 'FakeCheckout') navigation.navigate('FakeCheckout', { orderId, pickupCode, payment: next.payment });
      else setNotice(next.notice);
    });

  if (!order) {
    return (
      <Screen>
        <ErrorBanner error={error} onRetry={load} />
        {!error ? <Loading label="Loading your order…" /> : null}
      </Screen>
    );
  }

  const tz = undefined; // times are shown in the phone's time zone
  const open = ['scheduled', 'waiting_to_start'].includes(order.status);
  const owed = Number(order.payment.amountOwed) > 0;
  const paid = order.payment.isPaidInFull;
  const canPay = open && (owed || order.payment.canResume);
  const canStart = order.status === 'waiting_to_start' && order.startMethod === 'start_button' && paid;
  const inCooler = order.status === 'ready' && order.coolerNumber;
  // LLD Order Details "Navigation": rating and support actions for the customer who placed the order
  // (a guest proves it with the pickup code). Staff opening an order from a dashboard don't get them.
  const isCustomer = user ? String(order.userId) === String(user.id) : Boolean(pickupCode) && !order.userId;
  const canRate = isCustomer && Boolean(user) && order.status === 'picked_up';

  return (
    <Screen onRefresh={load} refreshing={false}>
      {notice ? <Notice tone="success">{notice}</Notice> : null}
      <ErrorBanner error={error} />

      <Card style={styles.codeCard}>
        <Muted>Pickup code</Muted>
        <Text style={styles.code} accessibilityLabel={`Pickup code ${order.pickupCode.split('').join(' ')}`}>
          {order.pickupCode}
        </Text>
        <Muted>
          {inCooler
            ? `Enter this at cooler ${order.coolerNumber} at ${order.storeName}, or scan the QR code.`
            : `Enter this at the pickup cooler at ${order.storeName}, or scan the QR code.`}
        </Muted>
        {order.qrCodeData && !FINISHED_STATUSES.includes(order.status) ? (
          <View
            style={styles.qr}
            accessible
            accessibilityRole="image"
            accessibilityLabel="QR code for your order. Hold it up to the cooler's scanner."
          >
            <QRCode value={order.qrCodeData} size={180} color={colors.text} backgroundColor="#FFFFFF" />
          </View>
        ) : null}
      </Card>

      <Card>
        <Row>
          <Text style={styles.label}>Status</Text>
          <Text style={styles.status}>{STATUS_LABELS[order.status] || order.status}</Text>
        </Row>
        {order.scheduledReadyTime ? (
          <Row>
            <Text style={styles.label}>Ready at</Text>
            <Text>{formatTime(order.scheduledReadyTime, tz)}</Text>
          </Row>
        ) : null}
        {inCooler ? (
          <Row>
            <Text style={styles.label}>Cooler</Text>
            <Text>{order.coolerNumber}</Text>
          </Row>
        ) : null}
        {order.estimatedReadyTime && order.status === 'in_progress' ? (
          <Row>
            <Text style={styles.label}>Estimated ready</Text>
            <Text>{formatTime(order.estimatedReadyTime, tz)}</Text>
          </Row>
        ) : null}
        <Row>
          <Text style={styles.label}>Payment</Text>
          <Text>{owed ? `${money(order.payment.amountOwed)} still owed` : paid ? 'Paid' : 'Payment not finished'}</Text>
        </Row>
        {Number(order.payment.amountRefunded) > 0 ? (
          <Row>
            <Text style={styles.label}>Refunded</Text>
            <Text>{money(order.payment.amountRefunded)}</Text>
          </Row>
        ) : null}
      </Card>

      <View style={styles.actions}>
        {canPay ? (
          <Button
            title={owed ? `Pay ${money(order.payment.amountOwed)}` : 'Finish paying'}
            onPress={pay}
            loading={busy === 'pay'}
          />
        ) : null}
        {canStart ? (
          <Button
            title="Start my order"
            accessibilityHint="The store starts making your drinks now"
            onPress={() => update('in_progress', 'Your drinks are being made!')}
            loading={busy === 'in_progress'}
          />
        ) : null}
        {open ? (
          <Button
            title="Cancel order"
            variant="secondary"
            onPress={() => update('canceled', 'Order canceled. Any payment is refunded automatically.')}
            loading={busy === 'canceled'}
          />
        ) : null}
      </View>
      {order.status === 'waiting_to_start' && order.startMethod === 'geolocation' && paid ? (
        <LocationStart orderId={orderId} pickupCode={pickupCode} onStarted={onLocationStart} />
      ) : null}
      {order.status === 'waiting_to_start' && order.startMethod === 'start_button' ? (
        <Muted>Press Start when you’re on your way. Once the store starts making your drinks, the order can’t be canceled.</Muted>
      ) : null}
      {isCustomer ? (
        <View style={styles.actions}>
          {canRate ? (
            <Button
              title="Rate your drinks"
              variant="secondary"
              onPress={() => navigation.navigate('RateOrder', { orderId })}
            />
          ) : null}
          {/* Separate from rating: a rating never asks for a refund or remake (LLD Rating "Support"). */}
          <Button
            title="Get help with this order"
            variant="link"
            accessibilityHint="Opens a chat about this order"
            onPress={() => navigation.navigate('Chat', { orderId, pickupCode })}
          />
        </View>
      ) : null}

      <SectionTitle>Items</SectionTitle>
      {order.items.map((item) => (
        <Row key={item.drink?.id}>
          <Text style={styles.item}>
            {item.quantity} × {item.drink?.name}
          </Text>
          <Text>{money(Number(item.unitPrice) * item.quantity)}</Text>
        </Row>
      ))}
      <Row>
        <Muted>Tax</Muted>
        <Muted>{money(order.taxAmount)}</Muted>
      </Row>
      <Row>
        <Text style={styles.label}>Total</Text>
        <Text style={styles.label}>{money(order.totalPrice)}</Text>
      </Row>
      <Button title="Back to home" variant="link" onPress={() => navigation.navigate('Home')} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  codeCard: { alignItems: 'center', backgroundColor: '#EAFBF5', borderColor: colors.mint },
  qr: { padding: spacing.sm, marginTop: spacing.sm, backgroundColor: '#FFFFFF', borderRadius: 8 },
  code: { fontFamily: fonts.display, fontSize: 44, letterSpacing: 6, color: colors.text },
  label: { fontWeight: '700', color: colors.text },
  status: { fontWeight: '700', color: colors.pinkDark },
  actions: { gap: spacing.sm },
  item: { color: colors.text, flexShrink: 1 },
});
