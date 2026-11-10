// Stand-in for Stripe's checkout sheet when the backend runs PAYMENT_PROVIDER=fake.
// No card data is collected. The buttons choose what the "card network" answers.
import React, { useState } from 'react';

import * as ordersApi from '../../api/orders';
import Button from '../../components/Button';
import { Card, Muted, Title } from '../../components/Card';
import { ErrorBanner, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { money } from '../../utils/format';

export default function FakeCheckoutScreen({ navigation, route }) {
  const { orderId, pickupCode, payment } = route.params;
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);

  const answer = async (outcome) => {
    setBusy(outcome);
    setError(null);
    try {
      const res = await ordersApi.simulateFakePayment(payment.processorPaymentId, outcome);
      const status = res.payment.paymentStatus;
      navigation.replace('OrderDetail', {
        orderId,
        pickupCode,
        notice:
          status === 'successful'
            ? 'Payment received.'
            : status === 'failed'
            ? 'Your card was declined. You can try paying again below.'
            : 'Your payment is processing.',
      });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  return (
    <Screen>
      <Title>Test checkout</Title>
      <Notice>
        This is a test payment screen. No real card is charged. It appears because the server is in test mode
        (PAYMENT_PROVIDER=fake).
      </Notice>
      <ErrorBanner error={error} />
      <Card>
        <Muted>Amount</Muted>
        <Title>{money(payment.amount)}</Title>
      </Card>
      <Button title="Pay (test card succeeds)" onPress={() => answer('succeed')} loading={busy === 'succeed'} />
      <Button title="Decline (test card fails)" variant="secondary" onPress={() => answer('decline')} loading={busy === 'decline'} />
      <Button title="Leave it processing" variant="link" onPress={() => answer('processing')} loading={busy === 'processing'} />
    </Screen>
  );
}
