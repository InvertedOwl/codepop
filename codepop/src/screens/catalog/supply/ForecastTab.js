// Supply dashboard: the saved forecast for a store (LLD GetSupplyForecast), soonest run-out first, with a
// rerun button that queues RunSupplyForecast in the background (LLD Supply Dashboard "Forecast flow"). Owner: Dev D.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as forecastingApi from '../../../api/forecasting';
import Button from '../../../components/Button';
import { Muted } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import { spacing } from '../../../theme';
import { Badge, Cell, Table, localDate, qty, shortDate, shortDateTime, sortRows, useLoad, useSort } from './shared';

const SOON_DAYS = 7; // flag items expected to run out within a week; the Shortfall column covers the 30 days

const VALUE = {
  name: (row) => row.name.toLowerCase(),
  runOut: (row) => row.predictedRunOutDate,
  shortfall: (row) => (row.expectedShortfall === null ? null : Number(row.expectedShortfall)),
};

export default function ForecastTab({ locations }) {
  const [storeId, setStoreId] = useState(locations.stores[0]?.id);
  if (!storeId) return <Muted>No stores are assigned to you yet.</Muted>;
  return (
    <View style={styles.wrap}>
      <ChipRow
        options={locations.stores.map((s) => s.id)}
        value={storeId}
        onChange={setStoreId}
        format={(id) => locations.stores.find((s) => s.id === id).name}
      />
      <StoreForecast key={storeId} storeId={storeId} />
    </View>
  );
}

function StoreForecast({ storeId }) {
  const forecast = useLoad(() => forecastingApi.getSupplyForecast({ storeId }), [storeId]);
  const [sort, onSort] = useSort('runOut');
  const [run, setRun] = useState({ queued: false, error: null, busy: false });
  const [showAll, setShowAll] = useState(false);

  const rerun = async () => {
    setRun({ queued: false, error: null, busy: true });
    try {
      await forecastingApi.runSupplyForecast({ storeIds: [storeId] });
      setRun({ queued: true, error: null, busy: false });
    } catch (error) {
      setRun({ queued: false, error, busy: false });
    }
  };

  if (forecast.loading && !forecast.data) return <Loading label="Loading the forecast…" />;
  if (forecast.error) return <ErrorBanner error={forecast.error} onRetry={forecast.reload} />;
  const items = forecast.data.items;
  const forecasted = items.filter((i) => !i.note);
  const missing = items.filter((i) => i.note);
  const madeAt = forecasted.map((i) => i.createdAt).sort().pop();
  const rows = sortRows(forecasted, sort, (row, key) => VALUE[key](row));
  const shown = showAll ? rows : rows.slice(0, 25);
  const soon = localDate(SOON_DAYS); // "YYYY-MM-DD" strings compare in date order

  return (
    <View style={styles.wrap}>
      <View style={styles.row}>
        <Muted>
          {madeAt ? `Last forecast ${shortDateTime(madeAt)} · ${shortDate(forecast.data.startDate)} to ${shortDate(forecast.data.endDate)}` : 'No forecast saved yet.'}
        </Muted>
        <Button title="Run forecast again" variant="secondary" onPress={rerun} loading={run.busy} />
        <Button title="Refresh" variant="link" onPress={forecast.reload} />
      </View>
      {run.queued ? <Notice tone="success">The forecast is running in the background. Refresh in a minute to see it.</Notice> : null}
      <ErrorBanner error={run.error} onRetry={rerun} />
      {forecasted.length ? (
        <Table
          label="Forecast by item"
          rowKey={(row) => row.ingredientId}
          rows={shown}
          sort={sort}
          onSort={onSort}
          columns={[
            {
              key: 'name',
              title: 'Item',
              flex: 2,
              sortable: true,
              render: (row) => (
                <>
                  <Cell strong>{row.name}</Cell>
                  {row.predictedRunOutDate && row.predictedRunOutDate <= soon ? (
                    <Badge tone="warning">Runs out soon</Badge>
                  ) : null}
                </>
              ),
            },
            { key: 'have', title: 'On hand', render: (row) => <Cell>{qty(row.currentQuantity, row.unit)}</Cell> },
            { key: 'use', title: '30-day use', render: (row) => <Cell>{qty(row.totalPredicted, row.unit)}</Cell> },
            { key: 'runOut', title: 'Runs out', sortable: true, render: (row) => <Cell>{shortDate(row.predictedRunOutDate)}</Cell> },
            {
              key: 'shortfall',
              title: 'Shortfall',
              sortable: true,
              render: (row) => <Cell>{Number(row.expectedShortfall) > 0 ? qty(row.expectedShortfall, row.unit) : 'None'}</Cell>,
            },
            {
              key: 'suggested',
              title: 'Suggested weekly',
              render: (row) => <Cell>{qty(row.suggestedQuantities?.weekly, row.unit)}</Cell>,
            },
            {
              key: 'schedule',
              title: 'Schedule',
              render: (row) => <Cell>{row.schedule ? `${qty(row.schedule.quantity)} ${row.schedule.frequency}` : 'None'}</Cell>,
            },
          ]}
        />
      ) : null}
      {rows.length > 25 ? (
        <Button
          title={showAll ? 'Show the first 25' : `Show all ${rows.length} items`}
          variant="link"
          onPress={() => setShowAll(!showAll)}
        />
      ) : null}
      {missing.length ? (
        <Muted>
          {missing.length} item{missing.length === 1 ? ' has' : 's have'} no forecast (
          {missing.slice(0, 5).map((i) => i.name).join(', ')}
          {missing.length > 5 ? ', …' : ''}). {missing[0].note}
        </Muted>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
});
