// Supply dashboard: pick a hub or store, then inspect its stock (LLD Supply Dashboard "Inventory flow"). Owner: Dev D.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as catalogApi from '../../../api/catalog';
import { Muted } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { ErrorBanner, Loading } from '../../../components/Feedback';
import { spacing } from '../../../theme';
import StockTable from './StockTable';
import { useLoad } from './shared';

export default function StockTab({ locations }) {
  const options = [
    ...locations.hubs.map((h) => ({ key: `hub:${h.id}`, label: `${h.name}${h.inYourRegion ? '' : ' (nearby region)'}` })),
    ...locations.stores.map((s) => ({ key: `store:${s.id}`, label: s.name })),
  ];
  const [selected, setSelected] = useState(options[0]?.key);
  if (!options.length) return <Muted>No hubs or stores are assigned to you yet.</Muted>;
  const [kind, id] = (selected || options[0].key).split(':');
  return (
    <View style={styles.wrap}>
      <ChipRow
        options={options.map((o) => o.key)}
        value={selected}
        onChange={setSelected}
        format={(key) => options.find((o) => o.key === key).label}
      />
      <LocationStock key={selected} kind={kind} id={id} />
    </View>
  );
}

function LocationStock({ kind, id }) {
  const stock = useLoad(() => (kind === 'hub' ? catalogApi.getHubInventory(id) : catalogApi.checkInventory(id)), [kind, id]);
  if (stock.loading && !stock.data) return <Loading label="Loading stock…" />;
  if (stock.error) return <ErrorBanner error={stock.error} onRetry={stock.reload} />;
  return kind === 'hub' ? (
    <View style={styles.wrap}>
      <Muted>“Available” is the hub's stock minus what its planned shipments will take.</Muted>
      <StockTable hub items={stock.data.items} label={`Stock at ${stock.data.name}`} />
    </View>
  ) : (
    <StockTable items={stock.data.ingredients} />
  );
}

const styles = StyleSheet.create({ wrap: { gap: spacing.sm } });
