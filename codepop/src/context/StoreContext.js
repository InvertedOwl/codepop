// The store the customer is ordering from. Chosen before building drinks, so availability and the
// AI's suggestions match that store (Requirements: a store must be selected before payment).
//
// The chosen store is saved on the device, including whether it was open when it was picked. That saved copy
// goes stale (a store picked at night still said "closed now" the next evening), so it is re-read from the
// server when the app starts, when it comes back to the foreground, and every minute while it is open.
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { AppState } from 'react-native';

import * as ordersApi from '../api/orders';
import { KEYS, loadJSON, saveJSON } from '../utils/storage';

const StoreContext = createContext(null);
const REFRESH_EVERY_MS = 60 * 1000;

// The current details of `saved` from the server (open now, next opening, hours), or null if it isn't listed.
async function fetchFresh(saved) {
  const { stores } = await ordersApi.getNearbyStores(saved.latitude, saved.longitude, 50);
  return stores.find((s) => s.id === saved.id) || null;
}

export function StoreProvider({ children }) {
  const [store, setStore] = useState(null);
  const latest = useRef(null); // the store as of the last render, for the timer and app-state callbacks
  latest.current = store;

  const selectStore = useCallback(async (next) => {
    setStore(next);
    await saveJSON(KEYS.store, next);
  }, []);

  // Re-read the selected store (open now? hours?) from the server. Returns it, or null.
  const refreshStore = useCallback(async () => {
    const saved = latest.current;
    if (!saved) return null;
    const fresh = await fetchFresh(saved);
    // Ignore the answer if the customer picked another store while it was loading.
    if (fresh && latest.current?.id === fresh.id) await selectStore(fresh);
    return fresh;
  }, [selectStore]);

  useEffect(() => {
    loadJSON(KEYS.store, null).then(setStore);
  }, []);

  // Keep the saved store's open/closed status current. Errors are ignored: the old copy stays shown, and
  // Checkout refreshes again (and the server checks the hours) before an order is placed.
  const storeId = store?.id;
  useEffect(() => {
    if (!storeId) return undefined;
    const refresh = () => refreshStore().catch(() => {});
    refresh();
    const timer = setInterval(refresh, REFRESH_EVERY_MS);
    const subscription = AppState.addEventListener('change', (state) => {
      if (state === 'active') refresh();
    });
    return () => {
      clearInterval(timer);
      subscription.remove();
    };
  }, [storeId, refreshStore]);

  const value = useMemo(() => ({ store, selectStore, refreshStore }), [store, selectStore, refreshStore]);
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useSelectedStore() {
  return useContext(StoreContext);
}
