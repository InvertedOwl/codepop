// Lets the header and navigation bar (which sit outside the screen stack) navigate.
import { createNavigationContainerRef, StackActions } from '@react-navigation/native';

export const navigationRef = createNavigationContainerRef();

// The screen on top: { name, params }, or null before navigation is ready.
export function currentRoute() {
  return navigationRef.isReady() ? navigationRef.getCurrentRoute() ?? null : null;
}

function sameParams(a = {}, b = {}) {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  return [...keys].every((k) => a[k] === b[k]);
}

// Go to a main destination. If it's already in the stack, go back to it (keeping its state,
// e.g. a half-built drink) instead of stacking a second copy on top. Without `params`, being on
// the screen at all counts as already there.
export function goToMain(name, params) {
  if (!navigationRef.isReady()) return;
  const current = currentRoute();
  if (current?.name === name && (params === undefined || sameParams(current.params, params))) return;
  const inStack = navigationRef.getRootState()?.routes.some((r) => r.name === name);
  if (inStack) navigationRef.dispatch(StackActions.popTo(name, params));
  else navigationRef.navigate(name, params);
}
