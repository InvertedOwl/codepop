// Runs the payment step after StartCardPayment and returns where to go next.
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
  if (res.provider === 'fake') {
    return { next: 'FakeCheckout', payment };
  }
  await presentStripeSheet(res.clientSecret);
  const confirmed = await ordersApi.confirmCardPayment(payment.processorPaymentId);
  return {
    next: 'OrderDetail',
    notice: confirmed.payment.paymentStatus === 'successful' ? 'Payment received.' : 'Your payment is processing.',
  };
}
