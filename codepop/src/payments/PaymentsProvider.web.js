// The Stripe React Native SDK doesn't run on the web build, so the web app skips it.
export default function PaymentsProvider({ children }) {
  return children;
}
