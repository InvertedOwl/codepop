// Supply dashboard: import supply usage history (LLD ImportSupplyUsageCSV). Every bad row is listed by line,
// field, and reason, and a file with any bad row saves nothing (LLD Supply Dashboard "CSV failures").
// On the web the file is picked from disk; on a phone the CSV text can be pasted. Owner: Dev D.
import React, { useState } from 'react';
import { Platform, StyleSheet, View } from 'react-native';

import * as forecastingApi from '../../../api/forecasting';
import Button from '../../../components/Button';
import { Muted, SectionTitle } from '../../../components/Card';
import { ErrorBanner, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { spacing } from '../../../theme';
import { Cell, Table, shortDate, useNarrow } from './shared';

const COLUMNS = ['store_address', 'supply_item', 'date', 'quantity_used']; // spaces after the commas are fine

export default function ImportTab() {
  const narrow = useNarrow();
  const [file, setFile] = useState(null); // { name, content }
  const [pasted, setPasted] = useState('');
  const [state, setState] = useState({ result: null, error: null, sending: false });

  const send = async () => {
    const upload = file || (pasted.trim() ? { name: 'pasted.csv', content: pasted } : null);
    if (!upload) return setState({ result: null, error: 'Choose a CSV file first.', sending: false });
    setState({ result: null, error: null, sending: true });
    try {
      setState({ result: await forecastingApi.importSupplyUsageCSV(upload.name, upload.content), error: null, sending: false });
    } catch (error) {
      setState({ result: null, error, sending: false }); // file problems: no file, not CSV, too big, wrong header
    }
  };

  const result = state.result;
  return (
    <View style={styles.wrap}>
      <SectionTitle>Import supply usage</SectionTitle>
      <Muted>
        A CSV of up to 10,000 rows. The first line names the columns, in this order: {COLUMNS.join(', ')}.
      </Muted>
      {Platform.OS === 'web' ? (
        <WebFilePicker
          onPick={(name, content) => {
            setFile({ name, content });
            setState({ result: null, error: null, sending: false });
          }}
        />
      ) : (
        <TextField label="Paste the CSV here" value={pasted} onChangeText={setPasted} multiline numberOfLines={6} />
      )}
      {file ? <Muted>Chosen: {file.name}</Muted> : null}
      <Button title="Check and import" onPress={send} loading={state.sending} />
      <ErrorBanner error={state.error} onRetry={file ? send : undefined} />
      {result?.status === 'succeeded' ? (
        <Notice tone="success">
          Imported {result.rowsWritten.toLocaleString()} rows for {result.stores.map((s) => s.name).join(', ')} from{' '}
          {shortDate(result.dateRange?.start)} to {shortDate(result.dateRange?.end)}. A new forecast is running in the
          background; check the Forecast tab in a minute.
        </Notice>
      ) : null}
      {result?.status === 'failed' ? (
        <View style={styles.wrap}>
          <Notice>
            Nothing was imported. {result.errors.length} problem{result.errors.length === 1 ? '' : 's'} in{' '}
            {result.rowsRead.toLocaleString()} rows. Fix them and import the file again.
          </Notice>
          <Table
            label="Problems in the file"
            rowKey={(e) => `${e.line}:${e.field}:${e.message}`}
            rows={result.errors.slice(0, 200)}
            columns={[
              { key: 'line', title: 'Line', render: (e) => <Cell strong>{narrow ? `Line ${e.line}` : e.line}</Cell> },
              { key: 'field', title: 'Column', flex: 2, render: (e) => <Cell>{e.field || 'whole row'}</Cell> },
              { key: 'message', title: 'Problem', flex: 4, render: (e) => <Cell>{e.message}</Cell> },
            ]}
          />
          {result.errors.length > 200 ? <Muted>Showing the first 200 problems.</Muted> : null}
        </View>
      ) : null}
    </View>
  );
}

// A plain file input: React Native Web renders it as an HTML element.
function WebFilePicker({ onPick }) {
  return React.createElement('input', {
    type: 'file',
    accept: '.csv,text/csv',
    'aria-label': 'Choose a supply usage CSV file',
    onChange: async (event) => {
      const chosen = event.target.files && event.target.files[0];
      if (chosen) onPick(chosen.name, await chosen.text());
    },
  });
}

const styles = StyleSheet.create({ wrap: { gap: spacing.sm } });
