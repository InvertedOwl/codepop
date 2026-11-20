// Helpers shared by the Orders and Revenue dashboard panels (Dev C).
import { useCallback, useEffect, useState } from 'react';

import * as catalogApi from '../../../api/catalog';
import { ChipRow } from '../../../components/Choice';
import { Muted } from '../../../components/Card';

// { data, error, loading, reload } for an async loader; reloads when `deps` change.
export function useLoad(load, deps) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const reload = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      setState({ data: await load(), error: null, loading: false });
    } catch (error) {
      setState((s) => ({ ...s, error, loading: false }));
    }
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    reload();
  }, [reload]);
  return { ...state, reload };
}

// The stores the signed-in manager, admin, or super_admin covers. `covers` comes from the dashboard
// (GetAccessibleInterfaces); until that is filled in it is null, so ask the server for the list instead.
// TODO(Sprint 2): drop the fallback once GetAccessibleInterfaces sends `covers` (Dev B).
export function useStaffStores(covers) {
  const fromCovers = covers?.stores?.length ? covers.stores : null;
  const fallback = useLoad(
    () => (fromCovers ? Promise.resolve({ stores: fromCovers }) : catalogApi.getSupplyLocations()),
    [fromCovers],
  );
  return { ...fallback, stores: fallback.data?.stores || null };
}

export function StorePicker({ stores, value, onChange }) {
  if (stores.length < 2) return <Muted>Store: {stores[0]?.name}</Muted>;
  const names = Object.fromEntries(stores.map((s) => [s.id, s.name]));
  return <ChipRow options={stores.map((s) => s.id)} value={value} onChange={onChange} format={(id) => names[id]} />;
}

// YYYY-MM-DD for the phone's local date, `daysAgo` days back.
export function localDate(daysAgo = 0) {
  const d = new Date();
  d.setDate(d.getDate() - daysAgo);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function minutes(stat, key = 'averageMinutes') {
  return stat ? `${stat[key]} min` : '—';
}

export function percent(rate) {
  return rate == null ? '—' : `${Math.round(rate * 100)}%`;
}
