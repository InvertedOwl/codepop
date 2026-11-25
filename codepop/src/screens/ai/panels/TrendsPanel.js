// Manager dashboard panel: Trends. Owner: Dev F. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
//
// The store's best-selling drinks (GetDrinkTrends) and most popular ingredients (GetPopularIngredients) for a
// recent period, for the Requirements' manager reports on sales and inventory trends.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as aiApi from '../../../api/ai';
import { Muted, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import { colors, spacing } from '../../../theme';
import { money } from '../../../utils/format';
import { StoreFilter, coveredStores, useLoad } from './shared';

const PERIODS = { 7: 'Last 7 days', 30: 'Last 30 days', 90: 'Last 90 days' };
const LIMIT = 5;

function localDate(daysAgo) {
  const d = new Date();
  d.setDate(d.getDate() - daysAgo);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export default function TrendsPanel({ covers }) {
  const stores = coveredStores(covers);
  const [storeId, setStoreId] = useState(null);
  const [days, setDays] = useState('30');

  if (!stores.length) {
    return <EmptyState title="No store assigned" message="Ask an admin to assign you to a store." />;
  }
  return (
    <View style={styles.wrap}>
      <StoreFilter stores={stores} value={storeId} onChange={setStoreId} />
      <ChipRow options={Object.keys(PERIODS)} value={days} onChange={setDays} format={(d) => PERIODS[d]} />
      <Reports key={`${storeId}-${days}`} storeId={storeId || (stores.length === 1 ? stores[0].id : undefined)} days={Number(days)} />
    </View>
  );
}

function Reports({ storeId, days }) {
  const range = { startDate: localDate(days - 1), endDate: localDate(0) };
  const drinks = useLoad(() => aiApi.getDrinkTrends(storeId, { ...range, sortBy: 'orders', limit: LIMIT }), [storeId, days]);
  const ingredients = useLoad(
    () => aiApi.getPopularIngredients(range.startDate, range.endDate, { storeId, limit: LIMIT }),
    [storeId, days],
  );

  return (
    <View style={styles.wrap}>
      <SectionTitle>Best-selling drinks</SectionTitle>
      {drinks.loading && !drinks.data ? <Loading label="Loading drinks…" /> : null}
      <ErrorBanner error={drinks.error} onRetry={drinks.reload} />
      {drinks.data && !drinks.data.drinks.length ? <Muted>No menu drinks were made in this period.</Muted> : null}
      {drinks.data?.drinks.map((d) => (
        <View key={d.drinkId} style={styles.row} accessibilityLabel={drinkLabel(d)}>
          <Text style={styles.rank}>{d.rank}.</Text>
          <View style={styles.grow}>
            <Text style={styles.name}>{d.name}</Text>
            <Muted>{drinkDetails(d)}</Muted>
          </View>
        </View>
      ))}
      {drinks.data?.summary ? (
        <Muted>
          {drinks.data.summary.map((s) => `${s.name}: ${s.quantity} ordered`).join(' · ')}
        </Muted>
      ) : null}

      <SectionTitle>Most popular ingredients</SectionTitle>
      {ingredients.loading && !ingredients.data ? <Loading label="Loading ingredients…" /> : null}
      <ErrorBanner error={ingredients.error} onRetry={ingredients.reload} />
      {ingredients.data && !ingredients.data.ingredients.length ? <Muted>No orders in this period.</Muted> : null}
      {ingredients.data?.ingredients.map((i) => (
        <View key={i.ingredientId} style={styles.row} accessibilityLabel={ingredientLabel(i)}>
          <Text style={styles.rank}>{i.rank}.</Text>
          <View style={styles.grow}>
            <Text style={styles.name}>{i.name}</Text>
            <Muted>{ingredientDetails(i)}</Muted>
          </View>
        </View>
      ))}
    </View>
  );
}

function drinkDetails(d) {
  const parts = [`${d.quantity} ordered`];
  if (d.revenue != null) parts.push(money(d.revenue));
  if (d.averageRating != null) parts.push(`${Number(d.averageRating).toFixed(1)} stars (${d.ratingCount})`);
  return parts.join(' · ');
}

function drinkLabel(d) {
  return `Rank ${d.rank}, ${d.name}: ${drinkDetails(d)}`;
}

function change(n) {
  if (n > 0) return `up ${n}`;
  if (n < 0) return `down ${-n}`;
  return 'no change';
}

function ingredientDetails(i) {
  const orders = `${i.orderCount} order${i.orderCount === 1 ? '' : 's'}`;
  return `In ${orders} (${Math.round(i.shareOfOrders * 100)}%) · ${change(i.orderCountChange)} from the period before · ${Number(i.totalUsed)} ${i.unit} used`;
}

function ingredientLabel(i) {
  return `Rank ${i.rank}, ${i.name}: ${ingredientDetails(i)}`;
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  row: { flexDirection: 'row', gap: spacing.sm, alignItems: 'flex-start' },
  rank: { fontWeight: '700', color: colors.pink, minWidth: 22 },
  grow: { flex: 1, gap: 2 },
  name: { fontWeight: '700', color: colors.text },
});
