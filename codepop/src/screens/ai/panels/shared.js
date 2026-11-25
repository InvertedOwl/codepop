// Helpers shared by the Alerts and Complaints dashboard panels (Dev F).
import React, { useCallback, useEffect, useState } from 'react';

import { Muted } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';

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

// The stores the dashboard covers (GetAccessibleInterfaces), never a guessed fallback (LLD).
export function coveredStores(covers) {
  return covers?.stores || [];
}

const ALL = 'all';

// Store filter: hidden for one store; "All stores" plus each store for several.
export function StoreFilter({ stores, value, onChange }) {
  if (stores.length < 2) return stores.length ? <Muted>Store: {stores[0].name}</Muted> : null;
  const names = Object.fromEntries(stores.map((s) => [s.id, s.name]));
  return (
    <ChipRow
      options={[ALL, ...stores.map((s) => s.id)]}
      value={value || ALL}
      onChange={(id) => onChange(id === ALL ? null : id)}
      format={(id) => (id === ALL ? 'All stores' : names[id])}
    />
  );
}

// "Nov 23, 2:05 PM" in the phone's time zone.
export function when(iso) {
  if (!iso) return '';
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(iso));
}

// "3 days" / "5 hours" / "12 minutes" since `iso`, for how long a ticket has waited.
export function waited(iso, now = Date.now()) {
  const minutes = Math.max(0, Math.round((now - new Date(iso).getTime()) / 60000));
  if (minutes >= 60 * 24) return plural(Math.floor(minutes / (60 * 24)), 'day');
  if (minutes >= 60) return plural(Math.floor(minutes / 60), 'hour');
  return plural(minutes, 'minute');
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? '' : 's'}`;
}
