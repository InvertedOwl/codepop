// Supply dashboard: shipments by status, sending and canceling them, and manual routing (LLD Supply Dashboard
// "Manual routing": source, destination, items, quantities, and date; distance, the hub's available stock,
// and any errors are shown before the shipment is saved). Owner: Dev D.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as catalogApi from '../../../api/catalog';
import Button from '../../../components/Button';
import { Muted, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { spacing } from '../../../theme';
import ItemLines, { flattenIngredients, itemsForApi } from './ItemLines';
import ShipmentList from './ShipmentList';
import { Cell, SHIPMENT_STATUS, Table, localDate, qty, shortDate, useLoad } from './shared';

const FILTERS = ['active', 'planned', 'in_transit', 'delivered', 'canceled'];
const FILTER_LABELS = { active: 'Planned or in transit', ...SHIPMENT_STATUS };

export default function ShipmentsTab({ locations }) {
  const [filter, setFilter] = useState('active');
  const [busy, setBusy] = useState(null);
  const [message, setMessage] = useState(null);
  const [actionError, setActionError] = useState(null);
  const statuses = filter === 'active' ? ['planned', 'in_transit'] : [filter];
  const shipments = useLoadShipments(statuses);

  const change = async (shipment, status) => {
    setBusy(`${shipment.id}:${status}`);
    setActionError(null);
    setMessage(null);
    try {
      await catalogApi.updateShipmentStatus(shipment.id, status);
      setMessage(status === 'in_transit' ? `Sent to ${shipment.storeName}. The store confirms it when it arrives.` : 'Shipment canceled.');
      shipments.reload();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(null);
    }
  };

  return (
    <View style={styles.wrap}>
      <NewShipment locations={locations} onCreated={shipments.reload} />
      <SectionTitle>Shipments</SectionTitle>
      <ChipRow options={FILTERS} value={filter} onChange={setFilter} format={(f) => FILTER_LABELS[f]} />
      {message ? <Notice tone="success">{message}</Notice> : null}
      <ErrorBanner error={actionError} />
      {shipments.loading && !shipments.data ? <Loading label="Loading shipments…" /> : null}
      <ErrorBanner error={shipments.error} onRetry={shipments.reload} />
      {shipments.data && !shipments.data.length ? <Muted>No shipments here.</Muted> : null}
      {shipments.data?.length ? (
        <ShipmentList
          shipments={shipments.data}
          actions={(s) =>
            s.status === 'planned' ? (
              <>
                <Button title="Mark in transit" onPress={() => change(s, 'in_transit')} loading={busy === `${s.id}:in_transit`} />
                <Button title="Cancel shipment" variant="secondary" onPress={() => change(s, 'canceled')} loading={busy === `${s.id}:canceled`} />
              </>
            ) : s.status === 'in_transit' ? (
              <Muted>Waiting for the store to confirm it arrived.</Muted>
            ) : null
          }
        />
      ) : null}
    </View>
  );
}

function useLoadShipments(statuses) {
  const key = statuses.join(',');
  return useLoad(() => catalogApi.getShipments({ statuses }).then((res) => res.shipments), [key]);
}

function NewShipment({ locations, onCreated }) {
  const ingredients = useLoadIngredients();
  const [open, setOpen] = useState(false);
  const [source, setSource] = useState(locations.hubs[0] ? `hub:${locations.hubs[0].id}` : 'supplier');
  const [supplier, setSupplier] = useState('');
  const [storeId, setStoreId] = useState(locations.stores[0]?.id);
  const [date, setDate] = useState(localDate(1));
  const [lines, setLines] = useState([]);
  const [state, setState] = useState({ preview: null, error: null, busy: null, created: null });

  if (!open) {
    return (
      <View style={styles.wrap}>
        {state.created ? <Notice tone="success">{state.created}</Notice> : null}
        <Button title="Plan a new shipment" variant="secondary" onPress={() => setOpen(true)} />
      </View>
    );
  }

  const body = () => {
    const { items, error } = itemsForApi(lines);
    if (error) return { error };
    const from = source === 'supplier' ? { localSupplierName: supplier } : { supplyHubId: source.slice(4) };
    return { shipment: { storeId, scheduledDate: date.trim(), items, ...from } };
  };

  const submit = async (save) => {
    const { shipment, error } = body();
    if (error) return setState({ ...state, preview: null, error });
    setState({ ...state, busy: save ? 'save' : 'check', error: null });
    try {
      if (save) {
        const created = await catalogApi.createShipment(shipment); // the server checks everything again
        setState({ preview: null, error: null, busy: null, created: `Shipment planned for ${shortDate(created.scheduledDate)}.` });
        setLines([]);
        setOpen(false);
        onCreated();
      } else {
        setState({ ...state, preview: await catalogApi.previewShipment(shipment), error: null, busy: null });
      }
    } catch (err) {
      setState({ ...state, preview: null, error: err, busy: null });
    }
  };

  const sourceOptions = [...locations.hubs.map((h) => `hub:${h.id}`), 'supplier'];
  const preview = state.preview;
  return (
    <View style={styles.form}>
      <SectionTitle>New shipment</SectionTitle>
      <Muted>From</Muted>
      <ChipRow
        options={sourceOptions}
        value={source}
        onChange={(v) => {
          setSource(v);
          setState({ ...state, preview: null });
        }}
        format={(v) => (v === 'supplier' ? 'Local supplier' : locations.hubs.find((h) => `hub:${h.id}` === v).name)}
      />
      {source === 'supplier' ? <TextField label="Supplier name" value={supplier} onChangeText={setSupplier} maxLength={100} /> : null}
      <Muted>To</Muted>
      <ChipRow
        options={locations.stores.map((s) => s.id)}
        value={storeId}
        onChange={(v) => {
          setStoreId(v);
          setState({ ...state, preview: null });
        }}
        format={(id) => locations.stores.find((s) => s.id === id).name}
      />
      <View style={styles.narrow}>
        <TextField label="Delivery date (YYYY-MM-DD)" value={date} onChangeText={setDate} />
      </View>
      {ingredients.loading && !ingredients.data ? <Loading label="Loading items…" /> : null}
      <ErrorBanner error={ingredients.error} onRetry={ingredients.reload} />
      {ingredients.data ? (
        <ItemLines
          ingredients={ingredients.data}
          lines={lines}
          onChange={(next) => {
            setLines(next);
            setState({ ...state, preview: null });
          }}
        />
      ) : null}
      <ErrorBanner error={state.error} />
      {preview ? (
        <View style={styles.wrap}>
          <Notice>
            {preview.supplyHubName
              ? `${preview.supplyHubName} → ${preview.storeName}: ${qty(preview.distanceMiles)} miles.`
              : `${preview.localSupplierName} → ${preview.storeName}.`}{' '}
            Everything checks out. Save to plan it.
          </Notice>
          {preview.supplyHubName ? (
            <Table
              label="Hub stock for this shipment"
              rowKey={(row) => row.ingredientId}
              rows={preview.items}
              columns={[
                { key: 'name', title: 'Item', flex: 2, render: (row) => <Cell strong>{row.name}</Cell> },
                { key: 'quantity', title: 'Sending', render: (row) => <Cell>{qty(row.quantity, row.unit)}</Cell> },
                { key: 'available', title: 'Hub has free', render: (row) => <Cell>{qty(row.hubAvailable, row.unit)}</Cell> },
              ]}
            />
          ) : null}
        </View>
      ) : null}
      <View style={styles.row}>
        <Button title="Check" variant="secondary" onPress={() => submit(false)} loading={state.busy === 'check'} />
        <Button
          title="Save shipment"
          onPress={() => submit(true)}
          loading={state.busy === 'save'}
          disabled={!preview}
          accessibilityHint="Check the shipment first"
        />
        <Button title="Close" variant="link" onPress={() => setOpen(false)} />
      </View>
    </View>
  );
}

export function useLoadIngredients() {
  return useLoad(() => catalogApi.getIngredients().then((res) => flattenIngredients(res.ingredients)), []);
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  form: { gap: spacing.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  narrow: { width: 240 },
});
