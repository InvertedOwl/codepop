// Small pieces shared by the Inventory panel and the Supply dashboard. Owner: Dev D.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';

import Button from '../../../components/Button';
import { ChipRow } from '../../../components/Choice';
import { Text } from '../../../components/Text';
import { colors, radius, spacing } from '../../../theme';

// Below this window width, tables become a list of cards and long pickers collapse (phones).
export const NARROW = 600;
const COLLAPSE_PICKER_AFTER = 6;

export function useNarrow() {
  return useWindowDimensions().width < NARROW;
}

// Choose one store or hub. On a phone, a long list collapses to the current choice and a Change
// button, so the page's content isn't pushed below a wall of chips. options: [{ key, label }].
export function Picker({ label, options, value, onChange }) {
  const narrow = useNarrow();
  const [open, setOpen] = useState(false);
  const selected = options.find((o) => o.key === value);
  if (narrow && options.length > COLLAPSE_PICKER_AFTER && !open) {
    return (
      <View style={styles.pickerClosed}>
        <Text style={styles.pickerText}>
          <Text style={styles.strong}>{label}: </Text>
          {selected ? selected.label : 'None chosen'}
        </Text>
        <Button title="Change" variant="link" onPress={() => setOpen(true)} accessibilityLabel={`Change ${label.toLowerCase()}`} />
      </View>
    );
  }
  return (
    <View style={styles.pickerOpen}>
      <Text style={styles.th}>{label}</Text>
      <ChipRow
        options={options.map((o) => o.key)}
        value={value}
        onChange={(key) => {
          onChange(key);
          setOpen(false);
        }}
        format={(key) => options.find((o) => o.key === key).label}
      />
    </View>
  );
}

// Load data when `deps` change. Returns { data, error, loading, reload }. A failed load keeps the error
// apart from an empty answer, so screens never show "no stock" when the request failed.
export function useLoad(load, deps) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const latest = useRef(0);
  const run = useCallback(async () => {
    const call = ++latest.current;
    setState((s) => ({ ...s, error: null, loading: true }));
    try {
      const data = await load();
      if (call === latest.current) setState({ data, error: null, loading: false });
    } catch (error) {
      if (call === latest.current) setState({ data: null, error, loading: false });
    }
  }, deps); // the caller lists what `load` depends on

  useEffect(() => {
    run();
  }, [run]);
  return { ...state, reload: run };
}

// "12.50" -> "12.5 oz". Quantities arrive as strings, like money.
export function qty(value, unit) {
  if (value === null || value === undefined || value === '') return '—';
  const n = Number(value);
  const text = Number.isFinite(n) ? n.toLocaleString('en-US', { maximumFractionDigits: 2 }) : String(value);
  return unit ? `${text} ${unit}` : text;
}

// "2026-11-18" -> "Nov 18". Dates from the API are the store's local date, so no time zone shift.
export function shortDate(value) {
  if (!value) return '—';
  const [year, month, day] = String(value).slice(0, 10).split('-').map(Number);
  return new Date(year, month - 1, day).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

export function shortDateTime(value) {
  if (!value) return '—';
  return new Date(value).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}

// Today (or `offset` days from today) on this device, as "YYYY-MM-DD". The server checks dates in the store's time zone.
export function localDate(offset = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export const SHIPMENT_STATUS = {
  planned: 'Planned',
  in_transit: 'In transit',
  delivered: 'Delivered',
  canceled: 'Canceled',
};

export const FREQUENCIES = ['daily', 'weekly', 'biweekly', 'monthly'];
export const FREQUENCY_LABELS = { daily: 'Daily', weekly: 'Weekly', biweekly: 'Every 2 weeks', monthly: 'Monthly' };

// A short text label with a border. The words carry the meaning; color only repeats it (WCAG 1.4.1).
export function Badge({ children, tone = 'neutral' }) {
  return (
    <View style={[styles.badge, styles[`badge_${tone}`]]}>
      <Text style={[styles.badgeText, styles[`badgeText_${tone}`]]}>{children}</Text>
    </View>
  );
}

// A simple table. columns: [{ key, title, flex, render(row), sortable, cardLabel }]. sort: { key, direction }.
// cardLabel: false hides the column's title on phone cards (e.g. a column of buttons).
// On a phone each row becomes a card: the first column as its heading, the rest as "title  value" lines.
export function Table(props) {
  const narrow = useNarrow();
  return narrow ? <CardList {...props} /> : <WideTable {...props} />;
}

function arrowFor(sort, key) {
  return sort && sort.key === key ? (sort.direction === 'asc' ? ' ↑' : ' ↓') : '';
}

function CardList({ columns, rows, rowKey, sort, onSort, label }) {
  const [first, ...rest] = columns;
  const sortable = onSort ? columns.filter((c) => c.sortable) : [];
  return (
    <View style={styles.cards} accessibilityLabel={label}>
      {sortable.length ? (
        <View style={styles.sortRow}>
          <Text style={styles.sortLabel}>Sort by</Text>
          {sortable.map((col) => {
            const active = sort && sort.key === col.key;
            return (
              <Pressable
                key={col.key}
                accessibilityRole="button"
                accessibilityState={{ selected: Boolean(active) }}
                accessibilityLabel={`Sort by ${col.title}${active ? (sort.direction === 'asc' ? ', lowest first' : ', highest first') : ''}`}
                onPress={() => onSort(col.key)}
                style={[styles.sortButton, active && styles.sortButtonActive]}
              >
                <Text style={[styles.sortText, active && styles.strong]}>
                  {active ? '✓ ' : ''}
                  {col.title}
                  {arrowFor(sort, col.key)}
                </Text>
              </Pressable>
            );
          })}
        </View>
      ) : null}
      {rows.map((row) => (
        <View key={rowKey(row)} style={styles.card}>
          <View style={styles.cardHeading}>
            {first.render ? first.render(row) : <Text style={[styles.td, styles.strong]}>{String(row[first.key] ?? '—')}</Text>}
          </View>
          {rest.map((col) => (
            <View key={col.key} style={[styles.cardLine, col.cardLabel === false && styles.cardLineEnd]}>
              {col.cardLabel === false ? null : <Text style={styles.cardLabel}>{col.title}</Text>}
              <View style={styles.cardValue}>
                {col.render ? col.render(row) : <Text style={styles.td}>{String(row[col.key] ?? '—')}</Text>}
              </View>
            </View>
          ))}
        </View>
      ))}
    </View>
  );
}

function WideTable({ columns, rows, rowKey, sort, onSort, label }) {
  return (
    <View style={styles.table} accessibilityLabel={label}>
      <View style={[styles.tr, styles.thead]} accessibilityRole="header">
        {columns.map((col) => {
          const active = sort && sort.key === col.key;
          const arrow = active ? (sort.direction === 'asc' ? ' ↑' : ' ↓') : '';
          const title = <Text style={styles.th}>{`${col.title}${arrow}`}</Text>;
          return (
            <View key={col.key} style={[styles.cell, { flex: col.flex || 1 }]}>
              {col.sortable && onSort ? (
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={`Sort by ${col.title}${active ? (sort.direction === 'asc' ? ', lowest first' : ', highest first') : ''}`}
                  onPress={() => onSort(col.key)}
                >
                  {title}
                </Pressable>
              ) : (
                title
              )}
            </View>
          );
        })}
      </View>
      {rows.map((row) => (
        <View key={rowKey(row)} style={styles.tr}>
          {columns.map((col) => (
            <View key={col.key} style={[styles.cell, { flex: col.flex || 1 }]}>
              {col.render ? col.render(row) : <Text style={styles.td}>{String(row[col.key] ?? '—')}</Text>}
            </View>
          ))}
        </View>
      ))}
    </View>
  );
}

export function Cell({ children, strong }) {
  return <Text style={[styles.td, strong && styles.strong]}>{children}</Text>;
}

// Sorting state for a Table: tapping a column sorts by it; tapping it again flips the direction.
export function useSort(initialKey, initialDirection = 'asc') {
  const [sort, setSort] = useState({ key: initialKey, direction: initialDirection });
  const onSort = (key) =>
    setSort((s) => ({ key, direction: s.key === key && s.direction === 'asc' ? 'desc' : 'asc' }));
  return [sort, onSort];
}

export function sortRows(rows, sort, valueOf) {
  const sorted = [...rows].sort((a, b) => {
    const x = valueOf(a, sort.key);
    const y = valueOf(b, sort.key);
    if (x === y) return 0;
    if (x === null || x === undefined) return 1;
    if (y === null || y === undefined) return -1;
    return x < y ? -1 : 1;
  });
  return sort.direction === 'asc' ? sorted : sorted.reverse();
}

const styles = StyleSheet.create({
  badge: {
    alignSelf: 'flex-start',
    borderWidth: 1,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.sm,
    paddingVertical: 2,
  },
  badge_neutral: { borderColor: colors.border, backgroundColor: colors.surface },
  badge_warning: { borderColor: colors.red, backgroundColor: '#FFF1F3' },
  badge_success: { borderColor: colors.green, backgroundColor: '#EEF8F2' },
  badgeText: { fontSize: 13, fontWeight: '600', color: colors.text },
  badgeText_warning: { color: colors.red },
  badgeText_success: { color: colors.green },
  table: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, overflow: 'hidden' },
  tr: {
    flexDirection: 'row',
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.sm,
    gap: spacing.sm,
    alignItems: 'center',
  },
  thead: { backgroundColor: colors.surface },
  cell: { minWidth: 0 },
  th: { fontSize: 13, fontWeight: '700', color: colors.text },
  td: { fontSize: 14, color: colors.text },
  strong: { fontWeight: '700' },
  cards: { gap: spacing.sm },
  card: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, padding: spacing.sm, gap: spacing.xs },
  cardHeading: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm, marginBottom: 2 },
  cardLine: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: spacing.md },
  cardLineEnd: { justifyContent: 'flex-end' },
  cardLabel: { fontSize: 13, color: colors.muted, flexShrink: 0 },
  cardValue: { flexShrink: 1, alignItems: 'flex-end' },
  sortRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  sortLabel: { fontSize: 13, color: colors.muted },
  sortButton: {
    minHeight: 36,
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.md,
  },
  sortButtonActive: { borderColor: colors.pink, backgroundColor: colors.pinkLight },
  sortText: { fontSize: 13, color: colors.text },
  pickerClosed: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
  pickerText: { fontSize: 15, color: colors.text, flexShrink: 1 },
  pickerOpen: { gap: spacing.xs },
});
