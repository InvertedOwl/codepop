// Native (iOS/Android): Stripe's PaymentSheet. Requires EXPO_PUBLIC_STRIPE_PUBLISHABLE_KEY (pk_test_...)
// and the backend running PAYMENT_PROVIDER=stripe with a TEST secret key.
import { initPaymentSheet, presentPaymentSheet } from '@stripe/stripe-react-native';

export async function presentStripeSheet(clientSecret) {
  const init = await initPaymentSheet({ merchantDisplayName: 'CodePop', paymentIntentClientSecret: clientSecret });
  if (init.error) throw new Error(init.error.message);
  const result = await presentPaymentSheet();
  if (result.error) throw new Error(result.error.code === 'Canceled' ? 'Payment canceled.' : result.error.message);
}
