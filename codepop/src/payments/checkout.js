// Runs the payment step after StartCardPayment and returns where to go next. If the customer already started a
// payment (a closed checkout, or one the store finished starting after an outage), the server hands that one back.
//   provider "fake"   -> the in-app test checkout screen (no card data, no account needed)
//   provider "stripe" -> Stripe's PaymentSheet (native only; see stripeSheet.*.js)
import * as ordersApi from '../api/orders';
import { presentStripeSheet } from './stripeSheet';

export async function startPayment(order) {
  const pickupCode = order.pickupCode;
  const res = await ordersApi.startCardPayment(order.id, pickupCode);
  const payment = res.payment;

  if (payment.paymentStatus === 'queued') {
    return { next: 'OrderDetail', notice: 'Payments are offline at this store. We’ll finish your payment when it’s back.' };
  }
  // The test checkout can always finish a pending payment, even one left "processing" there: nothing else
  // would finish it, since the fake processor never does (Stripe does it by itself).
  if (res.provider === 'fake' && payment.paymentStatus === 'pending') {
    return { next: 'FakeCheckout', payment };
  }
  // An unfinished payment the server found already paid or still processing: nothing to show at checkout.
  if (res.resumed && !res.clientSecret) {
    return {
      next: 'OrderDetail',
      notice: payment.paymentStatus === 'successful' ? 'Payment received.' : 'Your payment is processing.',
    };
  }
  await presentStripeSheet(res.clientSecret);
  const confirmed = await ordersApi.confirmCardPayment(payment.processorPaymentId);
  return {
    next: 'OrderDetail',
    notice: confirmed.payment.paymentStatus === 'successful' ? 'Payment received.' : 'Your payment is processing.',
  };
}
