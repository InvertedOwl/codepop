// Manager dashboard panel: Inventory, supply requests, shipments. Owner: Dev D. Only the owner edits this file.
// Props: covers = { stores, region } from GetAccessibleInterfaces, or null while it is not loaded.
// Handle loading, empty, and error states inside the panel. The dashboard draws the card and title.
//
// LLD Manager Dashboard "Inventory": item, remaining stock, threshold, and last update, sortable by remaining
// stock; a supply request (items, quantities, the store); in-transit shipments with a control to confirm each
// one when it arrives. The store list comes from the server (getSupplyLocations), so the panel never guesses.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as catalogApi from '../../../api/catalog';
import Button from '../../../components/Button';
import { Muted, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { spacing } from '../../../theme';
import ItemLines, { flattenIngredients, itemsForApi } from '../supply/ItemLines';
import ShipmentList from '../supply/ShipmentList';
import StockTable from '../supply/StockTable';
import { localDate, qty, shortDate, useLoad } from '../supply/shared';

export default function InventoryPanel() {
  const locations = useLoad(() => catalogApi.getSupplyLocations(), []);
  const [storeId, setStoreId] = useState(null);

  if (locations.loading && !locations.data) return <Loading label="Loading your stores…" />;
  if (locations.error) return <ErrorBanner error={locations.error} onRetry={locations.reload} />;
  const stores = locations.data.stores;
  if (!stores.length) {
    return <EmptyState title="No store assigned" message="Ask an admin to assign you to a store." />;
  }
  const store = stores.find((s) => s.id === storeId) || stores[0];
  return (
    <View style={styles.wrap}>
      {stores.length > 1 ? (
        <ChipRow
          options={stores.map((s) => s.id)}
          value={store.id}
          onChange={setStoreId}
          format={(id) => stores.find((s) => s.id === id).name}
        />
      ) : null}
      <StoreInventory key={store.id} store={store} canRequest={locations.data.role === 'manager'} />
    </View>
  );
}

function StoreInventory({ store, canRequest }) {
  const stock = useLoad(() => catalogApi.checkInventory(store.id), [store.id]);
  const shipments = useLoad(
    () => catalogApi.getShipments({ storeId: store.id, statuses: ['in_transit', 'planned'] }),
    [store.id],
  );
  const [confirming, setConfirming] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [confirmed, setConfirmed] = useState(null);

  const confirm = async (shipment) => {
    setConfirming(shipment.id);
    setActionError(null);
    try {
      await catalogApi.updateShipmentStatus(shipment.id, 'delivered');
      setConfirmed(`Shipment from ${shipment.supplyHubName || shipment.localSupplierName} added to stock.`);
      shipments.reload();
      stock.reload();
    } catch (err) {
      setActionError(err);
    } finally {
      setConfirming(null);
    }
  };

  const incoming = shipments.data?.shipments || [];
  const inTransit = incoming.filter((s) => s.status === 'in_transit');
  const planned = incoming.filter((s) => s.status === 'planned');

  return (
    <View style={styles.wrap}>
      <Muted>Store: {store.name}</Muted>

      <SectionTitle>Stock</SectionTitle>
      {stock.loading && !stock.data ? <Loading label="Loading stock…" /> : null}
      <ErrorBanner error={stock.error} onRetry={stock.reload} />
      {stock.data ? <StockTable items={stock.data.ingredients} label={`Stock at ${store.name}`} /> : null}

      <SectionTitle>Incoming shipments</SectionTitle>
      {confirmed ? <Notice tone="success">{confirmed}</Notice> : null}
      <ErrorBanner error={actionError} />
      {shipments.loading && !shipments.data ? <Loading label="Loading shipments…" /> : null}
      <ErrorBanner error={shipments.error} onRetry={shipments.reload} />
      {shipments.data && !incoming.length ? <Muted>No shipments are on their way.</Muted> : null}
      {inTransit.length ? (
        <ShipmentList
          shipments={inTransit}
          actions={(s) => (
            <Button
              title="Confirm arrival"
              onPress={() => confirm(s)}
              loading={confirming === s.id}
              accessibilityHint="Adds this shipment's items to the store's stock"
            />
          )}
        />
      ) : null}
      {planned.length ? (
        <Muted>
          Planned: {planned.map((s) => `${s.supplyHubName || s.localSupplierName} on ${shortDate(s.scheduledDate)}`).join('; ')}
        </Muted>
      ) : null}

      <ShortageCheck store={store} />
      {canRequest ? <SupplyRequest store={store} /> : null}
    </View>
  );
}

function ShortageCheck({ store }) {
  const [days, setDays] = useState('2');
  const [state, setState] = useState({ result: null, error: null, loading: false });

  const run = async () => {
    setState({ result: null, error: null, loading: true });
    try {
      setState({ result: await catalogApi.checkForecastedShortages(store.id, Number(days) || 2), error: null, loading: false });
    } catch (error) {
      setState({ result: null, error, loading: false });
    }
  };

  const shortages = state.result?.shortages || [];
  return (
    <View style={styles.wrap}>
      <SectionTitle>Expected shortages</SectionTitle>
      <View style={styles.row}>
        <View style={styles.narrow}>
          <TextField label="Look ahead (days)" value={days} onChangeText={setDays} keyboardType="number-pad" />
        </View>
        <Button title="Check now" variant="secondary" onPress={run} loading={state.loading} />
      </View>
      {state.error?.code === 'no_forecast' ? (
        <Notice>This store has no forecast yet. Your logistics manager can import usage history to start one.</Notice>
      ) : (
        <ErrorBanner error={state.error} onRetry={run} />
      )}
      {state.result && !shortages.length ? (
        <Notice tone="success">Nothing is expected to run out in the next {state.result.daysAhead} days.</Notice>
      ) : null}
      {shortages.map((s) => (
        <Muted key={s.ingredientId}>
          {s.name}: {qty(s.quantity, s.unit)} left, runs out about {shortDate(s.predictedRunOutDate)}
        </Muted>
      ))}
    </View>
  );
}

function SupplyRequest({ store }) {
  const ingredients = useLoad(() => catalogApi.getIngredients(), []);
  const [lines, setLines] = useState([]);
  const [neededBy, setNeededBy] = useState(localDate(3));
  const [notes, setNotes] = useState('');
  const [state, setState] = useState({ sent: null, error: null, sending: false });

  const send = async () => {
    const { items, error } = itemsForApi(lines);
    if (error) return setState({ sent: null, error, sending: false });
    setState({ sent: null, error: null, sending: true });
    try {
      const result = await catalogApi.requestSupplies(store.id, { items, neededBy: neededBy.trim(), notes });
      const who =
        result.logisticsManagersNotified > 0
          ? `${result.logisticsManagersNotified} logistics manager${result.logisticsManagersNotified === 1 ? '' : 's'}`
          : 'the super admins (your region has no logistics manager)';
      setState({ sent: `Request sent to ${who}.`, error: null, sending: false });
      setLines([]);
      setNotes('');
    } catch (err) {
      setState({ sent: null, error: err, sending: false });
    }
  };

  return (
    <View style={styles.wrap}>
      <SectionTitle>Request supplies</SectionTitle>
      <Muted>Your region's logistics manager plans a shipment from the request.</Muted>
      {ingredients.loading && !ingredients.data ? <Loading label="Loading items…" /> : null}
      <ErrorBanner error={ingredients.error} onRetry={ingredients.reload} />
      {ingredients.data ? (
        <ItemLines ingredients={flattenIngredients(ingredients.data.ingredients)} lines={lines} onChange={setLines} />
      ) : null}
      <View style={styles.row}>
        <View style={styles.narrow}>
          <TextField label="Needed by (YYYY-MM-DD)" value={neededBy} onChangeText={setNeededBy} placeholder="Optional" />
        </View>
      </View>
      <TextField label="Notes for logistics (optional)" value={notes} onChangeText={setNotes} maxLength={500} multiline />
      {state.sent ? <Notice tone="success">{state.sent}</Notice> : null}
      <ErrorBanner error={state.error} />
      <Button title="Send request" onPress={send} loading={state.sending} disabled={!lines.length} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  row: { flexDirection: 'row', alignItems: 'flex-end', gap: spacing.sm, flexWrap: 'wrap' },
  narrow: { width: 200 },
});
