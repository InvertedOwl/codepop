// Native: wraps the app in Stripe's provider (used only when the backend runs PAYMENT_PROVIDER=stripe).
import { StripeProvider } from '@stripe/stripe-react-native';
import React from 'react';

import { STRIPE_PUBLISHABLE_KEY } from '../api/config';

export default function PaymentsProvider({ children }) {
  return <StripeProvider publishableKey={STRIPE_PUBLISHABLE_KEY}>{children}</StripeProvider>;
}
