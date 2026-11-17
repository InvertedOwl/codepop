// Supply dashboard: recurring supply schedules (LLD SaveSupplySchedule, GetSupplySchedules,
// DeleteSupplySchedule). A schedule below the forecast is still saved, with the server's warning shown. Owner: Dev D.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as forecastingApi from '../../../api/forecasting';
import Button from '../../../components/Button';
import { Muted, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { spacing } from '../../../theme';
import { useLoadIngredients } from './ShipmentsTab';
import { Cell, FREQUENCIES, FREQUENCY_LABELS, Table, localDate, qty, shortDate, useLoad } from './shared';

export default function SchedulesTab({ locations }) {
  const schedules = useLoad(() => forecastingApi.getSupplySchedules().then((res) => res.schedules), []);
  const [editing, setEditing] = useState(null); // null, "new", or a schedule
  const [message, setMessage] = useState(null);
  const [actionError, setActionError] = useState(null);

  const remove = async (schedule) => {
    setActionError(null);
    try {
      await forecastingApi.deleteSupplySchedule(schedule.id);
      setMessage({ text: `Removed the ${schedule.ingredientName} schedule for ${schedule.storeName}.` });
      schedules.reload();
    } catch (err) {
      setActionError(err);
    }
  };

  const saved = (result) => {
    setEditing(null);
    setMessage({ text: `Saved. ${result.schedule.ingredientName} from ${result.schedule.supplyHubName}.`, warning: result.warning });
    schedules.reload();
  };

  return (
    <View style={styles.wrap}>
      {message ? <Notice tone="success">{message.text}</Notice> : null}
      {message?.warning ? <Notice>{message.warning}</Notice> : null}
      <ErrorBanner error={actionError} />
      {editing ? (
        <ScheduleForm locations={locations} schedule={editing === 'new' ? null : editing} onSaved={saved} onClose={() => setEditing(null)} />
      ) : (
        <Button title="Add a supply schedule" variant="secondary" onPress={() => setEditing('new')} />
      )}
      <SectionTitle>Schedules</SectionTitle>
      {schedules.loading && !schedules.data ? <Loading label="Loading schedules…" /> : null}
      <ErrorBanner error={schedules.error} onRetry={schedules.reload} />
      {schedules.data && !schedules.data.length ? (
        <EmptyState title="No supply schedules yet" message="Add one to send an item to a store on a regular day." />
      ) : null}
      {schedules.data?.length ? (
        <Table
          label="Supply schedules"
          rowKey={(s) => s.id}
          rows={schedules.data}
          columns={[
            { key: 'store', title: 'Store', flex: 2, render: (s) => <Cell strong>{s.storeName}</Cell> },
            { key: 'item', title: 'Item', flex: 2, render: (s) => <Cell>{s.ingredientName}</Cell> },
            {
              key: 'what',
              title: 'Delivery',
              flex: 2,
              render: (s) => (
                <Cell>
                  {qty(s.quantity, s.unit)} {FREQUENCY_LABELS[s.frequency].toLowerCase()} from {shortDate(s.startDate)}
                </Cell>
              ),
            },
            { key: 'hub', title: 'Hub', flex: 2, render: (s) => <Cell>{s.supplyHubName}</Cell> },
            {
              key: 'actions',
              title: 'Actions',
              flex: 2,
              render: (s) => (
                <View style={styles.row}>
                  <Button title="Edit" variant="link" onPress={() => setEditing(s)} accessibilityLabel={`Edit ${s.ingredientName} for ${s.storeName}`} />
                  <Button title="Remove" variant="link" onPress={() => remove(s)} accessibilityLabel={`Remove ${s.ingredientName} for ${s.storeName}`} />
                </View>
              ),
            },
          ]}
        />
      ) : null}
    </View>
  );
}

function ScheduleForm({ locations, schedule, onSaved, onClose }) {
  const ingredients = useLoadIngredients();
  const [storeId, setStoreId] = useState(schedule?.storeId || locations.stores[0]?.id);
  const [hubId, setHubId] = useState(schedule?.supplyHubId || locations.hubs[0]?.id);
  const [ingredient, setIngredient] = useState(
    schedule ? { id: schedule.ingredientId, name: schedule.ingredientName, unit: schedule.unit } : null,
  );
  const [search, setSearch] = useState('');
  const [quantity, setQuantity] = useState(schedule ? String(Number(schedule.quantity)) : '');
  const [frequency, setFrequency] = useState(schedule?.frequency || 'weekly');
  const [startDate, setStartDate] = useState(schedule ? '' : localDate(1));
  const [state, setState] = useState({ error: null, saving: false });

  const term = search.trim().toLowerCase();
  const matches = term && ingredients.data ? ingredients.data.filter((i) => i.name.toLowerCase().includes(term)).slice(0, 8) : [];

  const save = async () => {
    if (!ingredient) return setState({ error: 'Choose an item.', saving: false });
    setState({ error: null, saving: true });
    try {
      const body = { storeId, ingredientId: ingredient.id, supplyHubId: hubId, quantity: quantity.trim(), frequency };
      if (startDate.trim()) body.startDate = startDate.trim();
      onSaved(await forecastingApi.saveSupplySchedule(body, schedule?.id));
    } catch (error) {
      setState({ error, saving: false });
    }
  };

  return (
    <View style={styles.wrap}>
      <SectionTitle>{schedule ? 'Edit schedule' : 'New schedule'}</SectionTitle>
      {schedule ? (
        <Muted>
          {schedule.storeName} · {schedule.ingredientName} (to change the store or item, remove this schedule and add a new one)
        </Muted>
      ) : (
        <>
          <Muted>Store</Muted>
          <ChipRow
            options={locations.stores.map((s) => s.id)}
            value={storeId}
            onChange={setStoreId}
            format={(id) => locations.stores.find((s) => s.id === id).name}
          />
          <TextField label="Item" value={ingredient ? ingredient.name : search} onChangeText={(t) => { setIngredient(null); setSearch(t); }} placeholder="Search, e.g. Coke" />
          {!ingredient && matches.length ? (
            <ChipRow options={matches.map((m) => m.id)} value={null} onChange={(id) => setIngredient(matches.find((m) => m.id === id))} format={(id) => matches.find((m) => m.id === id).name} />
          ) : null}
        </>
      )}
      <Muted>From hub</Muted>
      <ChipRow options={locations.hubs.map((h) => h.id)} value={hubId} onChange={setHubId} format={(id) => locations.hubs.find((h) => h.id === id).name} />
      <View style={styles.row}>
        <View style={styles.narrow}>
          <TextField label={`Quantity each time${ingredient ? ` (${ingredient.unit})` : ''}`} value={quantity} onChangeText={setQuantity} keyboardType="decimal-pad" />
        </View>
        <View style={styles.narrow}>
          <TextField
            label="First delivery (YYYY-MM-DD)"
            value={startDate}
            onChangeText={setStartDate}
            placeholder={schedule ? `Keep ${shortDate(schedule.startDate)}` : ''}
          />
        </View>
      </View>
      <ChipRow options={FREQUENCIES} value={frequency} onChange={setFrequency} format={(f) => FREQUENCY_LABELS[f]} />
      <ErrorBanner error={state.error} />
      <View style={styles.row}>
        <Button title="Save schedule" onPress={save} loading={state.saving} />
        <Button title="Cancel" variant="link" onPress={onClose} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'flex-end' },
  narrow: { width: 220 },
});
