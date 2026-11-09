// Lets the header and navigation bar (which sit outside the screen stack) navigate.
import { createNavigationContainerRef, StackActions } from '@react-navigation/native';

export const navigationRef = createNavigationContainerRef();

export function currentRouteName() {
  return navigationRef.isReady() ? navigationRef.getCurrentRoute()?.name ?? null : null;
}

// Go to a main destination. If it's already in the stack, go back to it (keeping its state,
// e.g. a half-built drink) instead of stacking a second copy on top.
export function goToMain(name) {
  if (!navigationRef.isReady() || currentRouteName() === name) return;
  const inStack = navigationRef.getRootState()?.routes.some((r) => r.name === name);
  if (inStack) navigationRef.dispatch(StackActions.popTo(name));
  else navigationRef.navigate(name);
}
