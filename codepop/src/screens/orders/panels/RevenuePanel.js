// Manager dashboard panel: Revenue and expenses. Owner: Dev C. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
//
// GetRevenueReport (with the change from the previous period), GetOrderStats (make time, cooler wait, on-time
// rate), GetStoreExpenses, and AddStoreExpense. A store with no sales shows $0.00, not an empty state.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as ordersApi from '../../../api/orders';
import Button from '../../../components/Button';
import { Muted, Row, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import TextField from '../../../components/TextField';
import { colors, spacing } from '../../../theme';
import { money, titleCase } from '../../../utils/format';
import { StorePicker, localDate, minutes, percent, useLoad, useStaffStores } from './shared';

const RANGES = { 7: 'Last 7 days', 30: 'Last 30 days', 90: 'Last 90 days' };
const CATEGORIES = ['supplies', 'repair', 'other'];

export default function RevenuePanel({ covers }) {
  const { stores, error, loading, reload } = useStaffStores(covers);
  const [storeId, setStoreId] = useState(null);
  const [days, setDays] = useState('7');

  if (loading && !stores) return <Loading label="Loading your stores…" />;
  if (error) return <ErrorBanner error={error} onRetry={reload} />;
  if (!stores?.length) return <EmptyState title="No store assigned" message="Ask an admin to assign you to a store." />;
  const store = stores.find((s) => s.id === storeId) || stores[0];
  const range = {
    storeId: store.id,
    startDate: localDate(Number(days) - 1),
    endDate: localDate(),
    groupBy: days === '7' ? 'day' : 'week',
  };
  return (
    <View style={styles.wrap}>
      <StorePicker stores={stores} value={store.id} onChange={setStoreId} />
      <ChipRow options={Object.keys(RANGES)} value={days} onChange={setDays} format={(d) => RANGES[d]} />
      <StoreRevenue key={`${store.id}-${days}`} store={store} range={range} />
    </View>
  );
}

function StoreRevenue({ store, range }) {
  const revenue = useLoad(() => ordersApi.getRevenueReport(range), [range.storeId, range.startDate]);
  const stats = useLoad(() => ordersApi.getOrderStats(range), [range.storeId, range.startDate]);
  const expenses = useLoad(
    () => ordersApi.getStoreExpenses(store.id, { startDate: range.startDate, endDate: range.endDate }),
    [range.storeId, range.startDate],
  );
  const afterExpense = () => {
    revenue.reload();
    expenses.reload();
  };

  return (
    <View style={styles.wrap}>
      <SectionTitle>Revenue</SectionTitle>
      {revenue.loading && !revenue.data ? <Loading label="Loading revenue…" /> : null}
      <ErrorBanner error={revenue.error} onRetry={revenue.reload} />
      {revenue.data ? <RevenueSummary report={revenue.data} /> : null}

      <SectionTitle>Orders and wait times</SectionTitle>
      {stats.loading && !stats.data ? <Loading label="Loading order times…" /> : null}
      <ErrorBanner error={stats.error} onRetry={stats.reload} />
      {stats.data ? <OrderStats stats={stats.data} /> : null}

      <SectionTitle>Expenses</SectionTitle>
      {expenses.loading && !expenses.data ? <Loading label="Loading expenses…" /> : null}
      <ErrorBanner error={expenses.error} onRetry={expenses.reload} />
      {expenses.data ? <ExpenseList data={expenses.data} /> : null}
      <AddExpense store={store} onAdded={afterExpense} />
    </View>
  );
}

function Line({ label, value, strong }) {
  return (
    <Row>
      <Text style={strong ? styles.strong : null}>{label}</Text>
      <Text style={strong ? styles.strong : null}>{value}</Text>
    </Row>
  );
}

function RevenueSummary({ report }) {
  const { total, change } = report;
  const net = Number(change.netAmount);
  const trend = net === 0 ? 'same as' : `${net > 0 ? 'up' : 'down'} ${money(Math.abs(net))} from`;
  return (
    <View style={styles.wrap}>
      <Line label="Sales (before tax)" value={money(total.grossAmount)} />
      <Line label="Refunds" value={`−${money(total.refundAmount)}`} />
      <Line label="Expenses" value={`−${money(total.expenseAmount)}`} />
      <Line label="Net" value={money(total.netAmount)} strong />
      <Muted>Net is {trend} the previous period.</Muted>
      {report.periods.length > 1
        ? report.periods.map((p) => (
            <Line key={p.startDate} label={`${report.groupBy === 'week' ? 'Week of ' : ''}${p.startDate}`} value={money(p.netAmount)} />
          ))
        : null}
    </View>
  );
}

function OrderStats({ stats }) {
  const t = stats.total;
  if (!t.orderCount) return <Muted>No orders in this period yet.</Muted>;
  const busiest = [...stats.ordersByHour]
    .filter((h) => h.orderCount)
    .sort((a, b) => b.orderCount - a.orderCount)
    .slice(0, 3)
    .map((h) => `${h.hour}:00`);
  return (
    <View style={styles.wrap}>
      <Line label="Orders" value={t.orderCount} />
      <Line label="Picked up / thrown out" value={`${t.countsByStatus.picked_up} / ${t.thrownOutCount}`} />
      <Line label="Make time (average / 90%)" value={`${minutes(t.makeTime)} / ${minutes(t.makeTime, 'p90Minutes')}`} />
      <Line label="Wait in cooler (average / 90%)" value={`${minutes(t.coolerWait)} / ${minutes(t.coolerWait, 'p90Minutes')}`} />
      <Line label="Scheduled orders ready on time" value={percent(t.onTimeRate)} />
      <Line label="Free remakes" value={`${t.remakeCount} (${percent(t.remakeRate)})`} />
      {busiest.length ? <Muted>Busiest hours: {busiest.join(', ')}</Muted> : null}
    </View>
  );
}

function ExpenseList({ data }) {
  return (
    <View style={styles.wrap}>
      {data.expenses.length ? (
        data.expenses.slice(0, 10).map((e) => (
          <Line key={e.id} label={`${e.date} · ${titleCase(e.category)} · ${e.description}`} value={money(e.amount)} />
        ))
      ) : (
        <Muted>No expenses in this period.</Muted>
      )}
      <Line label="Total expenses" value={money(data.total)} strong />
    </View>
  );
}

function AddExpense({ store, onAdded }) {
  const [form, setForm] = useState({ category: 'supplies', amount: '', description: '', date: localDate() });
  const [state, setState] = useState({ saving: false, error: null, saved: null });
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const save = async () => {
    setState({ saving: true, error: null, saved: null });
    try {
      const expense = await ordersApi.addStoreExpense(store.id, { ...form, date: form.date.trim() });
      setState({ saving: false, error: null, saved: `Added ${money(expense.amount)} for ${expense.description}.` });
      setForm((f) => ({ ...f, amount: '', description: '' }));
      onAdded();
    } catch (error) {
      setState({ saving: false, error, saved: null });
    }
  };

  return (
    <View style={styles.wrap}>
      <Muted>Add an expense. To fix a mistake, add a negative amount that says which expense it corrects.</Muted>
      <ChipRow options={CATEGORIES} value={form.category} onChange={set('category')} format={titleCase} />
      <View style={styles.row}>
        <View style={styles.narrow}>
          <TextField label="Amount ($)" value={form.amount} onChangeText={set('amount')} keyboardType="numbers-and-punctuation" />
        </View>
        <View style={styles.narrow}>
          <TextField label="Date (YYYY-MM-DD)" value={form.date} onChangeText={set('date')} />
        </View>
      </View>
      <TextField label="What was it for?" value={form.description} onChangeText={set('description')} maxLength={200} />
      {state.saved ? <Notice tone="success">{state.saved}</Notice> : null}
      <ErrorBanner error={state.error} />
      <Button
        title="Add expense"
        onPress={save}
        loading={state.saving}
        disabled={!form.amount.trim() || !form.description.trim()}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  narrow: { width: 180 },
  strong: { fontWeight: '700', color: colors.text },
});
