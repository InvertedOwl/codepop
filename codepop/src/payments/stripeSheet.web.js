// The Stripe React Native SDK does not run on the web build.
// TODO(Sprint 3): Stripe.js Payment Element for web. Until then use PAYMENT_PROVIDER=fake for web demos.
export async function presentStripeSheet() {
  throw new Error('Card payments on the website are not available yet. Please use the mobile app.');
}
