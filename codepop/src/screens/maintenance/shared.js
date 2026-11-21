// Small pieces shared by the repair dashboard and the Machines panel. Owner: Dev E.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Muted, Row } from '../../components/Card';
import { Text } from '../../components/Text';
import { colors, radius, spacing } from '../../theme';
import { titleCase } from '../../utils/format';

export const REFRESH_MS = 30000; // keeps the shutdown countdowns current

export const STATUSES = ['normal', 'warning', 'error', 'out_of_order', 'schedule_service', 'repair_start', 'repair_end'];
export const STATUS_LABELS = {
  normal: 'Normal',
  warning: 'Warning',
  error: 'Error',
  out_of_order: 'Out of order',
  schedule_service: 'Service needed',
  repair_start: 'Repair started',
  repair_end: 'Repair finished',
};
export const MACHINE_TYPES = ['soda_dispenser', 'syrup_pump', 'cream_dispenser', 'ice_machine'];

// Load data when `deps` change. Returns { data, error, loading, reload }. A reload keeps the old data on
// screen, and a failed load keeps its error apart from an empty answer.
export function useLoad(load, deps) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const latest = useRef(0);
  const reload = useCallback(async () => {
    const call = ++latest.current;
    setState((s) => ({ ...s, error: null, loading: true }));
    try {
      const data = await load();
      if (call === latest.current) setState({ data, error: null, loading: false });
    } catch (error) {
      if (call === latest.current) setState((s) => ({ ...s, error, loading: false }));
    }
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    reload();
  }, [reload]);
  return { ...state, reload };
}

// Reload every 30 seconds while the page is open.
export function useAutoRefresh(reload) {
  useEffect(() => {
    const timer = setInterval(reload, REFRESH_MS);
    return () => clearInterval(timer);
  }, [reload]);
}

// "2026-11-25" (a store's local date) or a full timestamp -> "Nov 25, 2026".
export function shortDate(value) {
  if (!value) return '—';
  const text = String(value);
  let date = new Date(text);
  if (text.length === 10) {
    const [year, month, day] = text.split('-').map(Number);
    date = new Date(year, month - 1, day); // a plain date: no time zone shift
  }
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

// Today (or `offset` days from today) on this device, as "YYYY-MM-DD". The server checks dates in the store's time zone.
export function localDate(offset = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

// 863993 -> "9 days", 5400 -> "1 hour", 90 -> "1 minute".
export function timeLeft(seconds) {
  const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;
  if (seconds >= 86400) return plural(Math.floor(seconds / 86400), 'day');
  if (seconds >= 3600) return plural(Math.floor(seconds / 3600), 'hour');
  if (seconds >= 60) return plural(Math.floor(seconds / 60), 'minute');
  return 'under a minute';
}

// A short text label with a border. The words carry the meaning; color only repeats it (WCAG 1.4.1).
export function Badge({ children, tone = 'neutral' }) {
  return (
    <View style={[styles.badge, styles[`badge_${tone}`]]}>
      <Text style={[styles.badgeText, styles[`badgeText_${tone}`]]}>{children}</Text>
    </View>
  );
}

function statusTone(machine) {
  if (machine.isShutDown || machine.status === 'out_of_order' || machine.status === 'error') return 'bad';
  if (machine.status === 'normal' || machine.status === 'repair_end') return 'good';
  return 'warn';
}

// Everything staff need to know about one machine, in words.
export function MachineFacts({ machine, showStore = true }) {
  const fills = machine.isShutDown
    ? 'Shut down. It cannot fill orders until it is repaired.'
    : machine.canFillOrders
      ? 'Filling orders'
      : 'Not filling orders';
  return (
    <View style={styles.facts}>
      <Row>
        <Text style={styles.name}>{titleCase(machine.machineType)}</Text>
        <Badge tone={statusTone(machine)}>
          {machine.isShutDown ? 'Shut down · ' : ''}
          {STATUS_LABELS[machine.status] || machine.status}
        </Badge>
      </Row>
      {showStore ? <Muted>{machine.storeName}</Muted> : null}
      <Text style={styles.line}>{fills}</Text>
      {machine.secondsUntilShutdown != null ? (
        <Text style={[styles.line, styles.strong]}>
          Shuts down in {timeLeft(machine.secondsUntilShutdown)} unless it is serviced
        </Text>
      ) : null}
      {machine.serviceDueBy ? (
        <Text style={[styles.line, machine.isOverdue && styles.strong]}>
          {machine.isOverdue ? 'Service overdue since ' : 'Service due by '}
          {shortDate(machine.serviceDueBy)}
        </Text>
      ) : null}
      <Muted>
        {machine.openVisit ? `Next visit: ${shortDate(machine.openVisit.scheduledDate)}` : 'No visit scheduled'}
      </Muted>
    </View>
  );
}

const styles = StyleSheet.create({
  facts: { gap: 2 },
  name: { fontWeight: '700', fontSize: 16, color: colors.text, flexShrink: 1 },
  line: { color: colors.text, fontSize: 15 },
  strong: { fontWeight: '700' },
  badge: { borderWidth: 1.5, borderRadius: radius.pill, paddingHorizontal: spacing.sm, paddingVertical: 2 },
  badge_neutral: { borderColor: colors.border },
  badge_good: { borderColor: colors.green },
  badge_warn: { borderColor: colors.pinkDark },
  badge_bad: { borderColor: colors.red, backgroundColor: '#FDECEF' },
  badgeText: { fontSize: 13, fontWeight: '700', color: colors.text },
  badgeText_neutral: {},
  badgeText_good: { color: colors.green },
  badgeText_warn: { color: colors.pinkDark },
  badgeText_bad: { color: colors.red },
});
