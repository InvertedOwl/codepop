// Repair dashboard: import machine maintenance records (LLD ImportMaintenanceCSV). Every bad row is listed by
// line, column, and reason, and a file with any bad row saves nothing.
// On the web the file is picked from disk; on a phone the CSV text can be pasted. Owner: Dev E.
import React, { useState } from 'react';
import { Platform, StyleSheet, View } from 'react-native';

import * as maintenanceApi from '../../../api/maintenance';
import Button from '../../../components/Button';
import { Muted, SectionTitle } from '../../../components/Card';
import { ErrorBanner, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { Text } from '../../../components/Text';
import { colors, spacing } from '../../../theme';

const COLUMNS = ['store_address', 'machine_type', 'operational_date', 'status_date', 'status'];
const SHOWN_ERRORS = 200;

export default function ImportTab() {
  const [file, setFile] = useState(null); // { name, content }
  const [pasted, setPasted] = useState('');
  const [state, setState] = useState({ result: null, error: null, sending: false });

  const send = async () => {
    const upload = file || (pasted.trim() ? { name: 'pasted.csv', content: pasted } : null);
    if (!upload) return setState({ result: null, error: 'Choose a CSV file first.', sending: false });
    setState({ result: null, error: null, sending: true });
    try {
      const result = await maintenanceApi.importMaintenanceCSV(upload.name, upload.content);
      setState({ result, error: null, sending: false });
    } catch (error) {
      setState({ result: null, error, sending: false }); // file problems: no file, not CSV, too big, wrong header
    }
  };

  const result = state.result;
  return (
    <View style={styles.wrap}>
      <SectionTitle>Import maintenance records</SectionTitle>
      <Muted>A CSV of up to 10,000 rows. The first line names the columns, in this order: {COLUMNS.join(',')}</Muted>
      <Muted>
        Example row: 50 N Main St, Logan, UT (in quotes), soda_dispenser, 2025-01-15, 2026-11-01 14:30, warning. A
        machine that is not in CodePop yet is added.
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
      <ErrorBanner error={state.error} />
      {result?.status === 'succeeded' ? (
        <Notice tone="success">
          Imported {result.rowsWritten.toLocaleString()} of {result.rowsRead.toLocaleString()} rows.{' '}
          {result.rowsSkipped ? `${result.rowsSkipped.toLocaleString()} were already imported. ` : ''}
          Machines added: {result.machinesCreated}. Machines updated: {result.machinesUpdated}.
        </Notice>
      ) : null}
      {result?.status === 'failed' ? (
        <View style={styles.wrap}>
          <Notice>
            Nothing was imported. {result.errors.length} problem{result.errors.length === 1 ? '' : 's'} in{' '}
            {result.rowsRead.toLocaleString()} rows. Fix them and import the file again.
          </Notice>
          {result.errors.slice(0, SHOWN_ERRORS).map((e) => (
            <View key={`${e.line}:${e.field}:${e.message}`} style={styles.problem}>
              <Text style={styles.strong}>
                Line {e.line} · {e.field || 'whole row'}
              </Text>
              <Text style={styles.line}>{e.message}</Text>
            </View>
          ))}
          {result.errors.length > SHOWN_ERRORS ? <Muted>Showing the first {SHOWN_ERRORS} problems.</Muted> : null}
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
    'aria-label': 'Choose a maintenance records CSV file',
    onChange: async (event) => {
      const chosen = event.target.files && event.target.files[0];
      if (chosen) onPick(chosen.name, await chosen.text());
    },
  });
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  problem: { paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  strong: { fontWeight: '700', color: colors.text },
  line: { color: colors.text, fontSize: 15 },
});
