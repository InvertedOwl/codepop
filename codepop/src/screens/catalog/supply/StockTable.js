// Stock levels as a sortable table: item, remaining stock, low-stock level, last update, and the
// forecast's run-out date (LLD Manager Dashboard "Inventory"). Hub stock adds what is still available
// after planned shipments. Owner: Dev D.
import React, { useState } from 'react';
import { StyleSheet } from 'react-native';

import Button from '../../../components/Button';
import { Muted } from '../../../components/Card';
import { EmptyState } from '../../../components/Feedback';
import { Badge, Cell, Table, qty, shortDate, shortDateTime, sortRows, useNarrow, useSort } from './shared';

const styles = StyleSheet.create({ small: { fontSize: 12 } });

const VALUE = {
  name: (row) => row.name.toLowerCase(),
  quantity: (row) => Number(row.quantity),
  runOut: (row) => row.predictedRunOutDate,
  available: (row) => Number(row.available),
};

export default function StockTable({ items, hub = false, label = 'Stock levels' }) {
  const limit = useNarrow() ? 5 : 15; // phones show rows as tall cards, so fewer before "Show all"
  const [sort, onSort] = useSort('quantity');
  const [showAll, setShowAll] = useState(false);
  if (!items.length) {
    return <EmptyState title="No stock recorded yet" message="Items appear here after their first delivery or restock." />;
  }
  const sorted = sortRows(items, sort, (row, key) => VALUE[key](row));
  const rows = showAll ? sorted : sorted.slice(0, limit);
  const columns = [
    {
      key: 'name',
      title: 'Item',
      flex: 2,
      sortable: true,
      render: (row) => (
        <>
          <Cell strong>{row.name}</Cell>
          {row.isLow ? <Badge tone="warning">{Number(row.quantity) <= 0 ? 'Out' : 'Low'}</Badge> : null}
        </>
      ),
    },
    {
      key: 'quantity',
      title: 'Remaining',
      flex: 1.5,
      sortable: true,
      render: (row) => (
        <>
          <Cell>{qty(row.quantity, row.unit)}</Cell>
          <Muted style={styles.small}>Low at {qty(row.thresholdLevel)}</Muted>
        </>
      ),
    },
    hub
      ? { key: 'available', title: 'Available', sortable: true, render: (row) => <Cell>{qty(row.available, row.unit)}</Cell> }
      : { key: 'runOut', title: 'Runs out', sortable: true, render: (row) => <Cell>{shortDate(row.predictedRunOutDate)}</Cell> },
    { key: 'updated', title: 'Updated', flex: 1.2, render: (row) => <Cell>{shortDateTime(row.lastUpdated)}</Cell> },
  ];
  return (
    <>
      <Table label={label} columns={columns} rows={rows} rowKey={(row) => row.ingredientId} sort={sort} onSort={onSort} />
      {sorted.length > limit ? (
        <Button
          title={showAll ? `Show the first ${limit}` : `Show all ${sorted.length} items`}
          variant="link"
          onPress={() => setShowAll(!showAll)}
        />
      ) : null}
    </>
  );
}
