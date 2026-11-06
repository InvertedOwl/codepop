// AsyncStorage helpers that never throw (storage can fail on some web browsers).
import AsyncStorage from '@react-native-async-storage/async-storage';

export async function loadJSON(key, fallback) {
  try {
    const raw = await AsyncStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

export async function saveJSON(key, value) {
  try {
    if (value === null || value === undefined) await AsyncStorage.removeItem(key);
    else await AsyncStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Not fatal: the app keeps working for this session.
  }
}

export const KEYS = {
  auth: 'codepop.auth',
  cart: 'codepop.cart',
  store: 'codepop.store',
  guestOrders: 'codepop.guestOrders', // [{id, pickupCode, storeName, createdAt}] for guests
};
