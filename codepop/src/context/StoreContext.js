// The store the customer is ordering from. Chosen before building drinks, so availability and the
// AI's suggestions match that store (Requirements: a store must be selected before payment).
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import * as ordersApi from '../api/orders';
import { KEYS, loadJSON, saveJSON } from '../utils/storage';

const StoreContext = createContext(null);

export function StoreProvider({ children }) {
  const [store, setStore] = useState(null);

  useEffect(() => {
    loadJSON(KEYS.store, null).then(setStore);
  }, []);

  const selectStore = useCallback(async (next) => {
    setStore(next);
    await saveJSON(KEYS.store, next);
  }, []);

  // Re-read the selected store (open now? hours?) from the server.
  const refreshStore = useCallback(async () => {
    if (!store) return null;
    const { stores } = await ordersApi.getNearbyStores(store.latitude, store.longitude, 50);
    const fresh = stores.find((s) => s.id === store.id);
    if (fresh) await selectStore(fresh);
    return fresh || null;
  }, [store, selectStore]);

  const value = useMemo(() => ({ store, selectStore, refreshStore }), [store, selectStore, refreshStore]);
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useSelectedStore() {
  return useContext(StoreContext);
}
