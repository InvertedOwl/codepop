// ReportUserLocation: while a "start when I'm close" order waits, sends the phone's location every
// 15 seconds so the store starts it about 500 yards away. The location is only sent, never stored.
import * as Location from 'expo-location';
import React, { useEffect, useRef, useState } from 'react';

import * as ordersApi from '../../api/orders';
import { Muted } from '../../components/Card';
import { Notice } from '../../components/Feedback';

const REPORT_EVERY_MS = 15000; // the backend accepts one report per order every 15 seconds

export default function LocationStart({ orderId, pickupCode, onStarted }) {
  const [state, setState] = useState({ kind: 'checking' });
  const started = useRef(false);

  useEffect(() => {
    let active = true;
    let timer = null;

    const report = async () => {
      try {
        const permission = await Location.requestForegroundPermissionsAsync();
        if (!active) return;
        if (permission.status !== 'granted') {
          setState({ kind: 'denied' });
          return; // no more reports until the screen is opened again
        }
        const { coords } = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
        const result = await ordersApi.reportUserLocation(orderId, coords.latitude, coords.longitude, pickupCode);
        if (!active) return;
        if (result.started) {
          started.current = true;
          onStarted();
          return;
        }
        setState({ kind: 'waiting', result });
      } catch (err) {
        if (!active) return;
        if (err.code !== 'too_many_requests') setState({ kind: 'error', message: err.message });
      }
      if (active && !started.current) timer = setTimeout(report, REPORT_EVERY_MS);
    };

    report();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [orderId, pickupCode, onStarted]);

  if (state.kind === 'denied') {
    return (
      <Notice>
        Allow location access for CodePop so we can start your order when you’re close, then open this order again.
      </Notice>
    );
  }
  if (state.kind === 'error') return <Notice>{state.message}</Notice>;
  if (state.kind === 'waiting') {
    const { distanceMiles, message } = state.result;
    return (
      <Muted>
        {message} You’re about {distanceMiles} miles away.
      </Muted>
    );
  }
  return <Muted>Checking your location…</Muted>;
}
