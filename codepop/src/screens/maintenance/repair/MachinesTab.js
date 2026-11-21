// Repair dashboard: every machine at the caller's stores, most urgent first (LLD GetMachineStatuses), with
// status updates (SetMachineStatus), visits (ScheduleMaintenance), RetireMachine and AddMachine. Owner: Dev E.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as maintenanceApi from '../../../api/maintenance';
import Button from '../../../components/Button';
import { Muted, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { colors, spacing } from '../../../theme';
import { titleCase } from '../../../utils/format';
import { MACHINE_TYPES, MachineFacts, STATUS_LABELS, STATUSES, localDate, useAutoRefresh, useLoad } from '../shared';

const FILTERS = {
  all: { title: 'All machines', query: {} },
  problems: {
    title: 'Needs attention',
    query: { statuses: ['warning', 'error', 'out_of_order', 'schedule_service', 'repair_start'] },
  },
  due: { title: 'Due within 7 days', query: { dueWithinDays: 7 } },
};

export default function MachinesTab({ covers }) {
  const [filter, setFilter] = useState('all');
  const list = useLoad(() => maintenanceApi.getMachineStatuses(FILTERS[filter].query), [filter]);
  const [open, setOpen] = useState(null); // { machineId, form: 'status' | 'visit' | 'retire' }
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState(null);
  useAutoRefresh(list.reload);

  const done = (message) => {
    setOpen(null);
    setAdding(false);
    setSaved(message);
    list.reload();
  };
  const toggle = (machineId, form) => {
    setSaved(null);
    setOpen(open?.machineId === machineId && open.form === form ? null : { machineId, form });
  };

  const machines = list.data?.machines;
  return (
    <View style={styles.wrap}>
      <ChipRow options={Object.keys(FILTERS)} value={filter} onChange={setFilter} format={(key) => FILTERS[key].title} />
      {saved ? <Notice tone="success">{saved}</Notice> : null}
      <ErrorBanner error={list.error} onRetry={list.reload} />
      {list.loading && !machines ? <Loading label="Loading machines…" /> : null}
      {machines && !machines.length ? (
        <EmptyState
          title={filter === 'all' ? 'No machines yet' : 'Nothing here right now'}
          message={filter === 'all' ? 'Add the first machine below.' : 'No machine matches this filter.'}
        />
      ) : null}
      {machines?.map((machine) => (
        <View key={machine.id} style={styles.machine}>
          <MachineFacts machine={machine} />
          <View style={styles.actions}>
            <Button title="Update status" variant="link" onPress={() => toggle(machine.id, 'status')} />
            <Button
              title={machine.openVisit ? 'Move visit' : 'Schedule visit'}
              variant="link"
              onPress={() => toggle(machine.id, 'visit')}
            />
            <Button title="Retire" variant="link" onPress={() => toggle(machine.id, 'retire')} />
          </View>
          {open?.machineId === machine.id && open.form === 'status' ? <StatusForm machine={machine} onDone={done} /> : null}
          {open?.machineId === machine.id && open.form === 'visit' ? <VisitForm machine={machine} onDone={done} /> : null}
          {open?.machineId === machine.id && open.form === 'retire' ? <RetireForm machine={machine} onDone={done} /> : null}
        </View>
      ))}
      {machines ? <Button title="Refresh" variant="link" onPress={list.reload} loading={list.loading} /> : null}

      {adding ? (
        <AddMachineForm covers={covers} onDone={done} onCancel={() => setAdding(false)} />
      ) : (
        <Button title="Add a machine" variant="secondary" onPress={() => setAdding(true)} />
      )}
    </View>
  );
}

// Runs one save and keeps its error next to the form. `save` returns the success message.
function useSave(onDone) {
  const [state, setState] = useState({ error: null, saving: false });
  const run = async (save) => {
    setState({ error: null, saving: true });
    try {
      onDone(await save());
    } catch (error) {
      setState({ error, saving: false });
    }
  };
  return { ...state, run };
}

function StatusForm({ machine, onDone }) {
  const [status, setStatus] = useState(machine.status);
  const [notes, setNotes] = useState('');
  const { error, saving, run } = useSave(onDone);
  const name = titleCase(machine.machineType);
  const save = () =>
    run(async () => {
      await maintenanceApi.setMachineStatus(machine.id, status, notes.trim());
      return `${name} at ${machine.storeName} is now: ${STATUS_LABELS[status]}.`;
    });
  return (
    <View style={styles.form}>
      <SectionTitle>New status</SectionTitle>
      <ChipRow options={STATUSES} value={status} onChange={setStatus} format={(s) => STATUS_LABELS[s]} />
      <TextField
        label={status === 'repair_end' ? 'What was found or done (required)' : 'Notes (optional)'}
        value={notes}
        onChangeText={setNotes}
        multiline
      />
      <ErrorBanner error={error} />
      <Button title="Save status" onPress={save} loading={saving} />
    </View>
  );
}

function VisitForm({ machine, onDone }) {
  const visit = machine.openVisit;
  const [date, setDate] = useState(visit ? visit.scheduledDate : localDate());
  const [notes, setNotes] = useState('');
  const { error, saving, run } = useSave(onDone);
  const save = () =>
    run(async () => {
      const body = { machineId: machine.id, scheduledDate: date.trim() };
      if (visit) body.visitId = visit.id;
      if (notes.trim()) body.notes = notes.trim();
      await maintenanceApi.scheduleMaintenance(body);
      return `Visit for the ${titleCase(machine.machineType).toLowerCase()} at ${machine.storeName} is set for ${date.trim()}.`;
    });
  return (
    <View style={styles.form}>
      <SectionTitle>{visit ? 'Move the visit' : 'Schedule a visit'}</SectionTitle>
      <Muted>The visit is assigned to you. It has to be on or before the day service is due.</Muted>
      <TextField label="Visit date (YYYY-MM-DD)" value={date} onChangeText={setDate} autoCapitalize="none" />
      <TextField label="Notes (optional)" value={notes} onChangeText={setNotes} multiline />
      <ErrorBanner error={error} />
      <Button title="Save visit" onPress={save} loading={saving} />
    </View>
  );
}

function RetireForm({ machine, onDone }) {
  const [reason, setReason] = useState('');
  const { error, saving, run } = useSave(onDone);
  const save = () =>
    run(async () => {
      await maintenanceApi.retireMachine(machine.id, reason.trim());
      return `${titleCase(machine.machineType)} at ${machine.storeName} was retired.`;
    });
  return (
    <View style={styles.form}>
      <SectionTitle>Retire this machine</SectionTitle>
      <Muted>A retired machine can never fill orders again. Its history is kept.</Muted>
      <TextField label="Why is it being retired? (10 to 500 characters)" value={reason} onChangeText={setReason} multiline />
      <ErrorBanner error={error} />
      <Button title="Retire machine" variant="danger" onPress={save} loading={saving} />
    </View>
  );
}

const LIMIT_UNITS = { days: 86400, minutes: 60 };

function AddMachineForm({ covers, onDone, onCancel }) {
  // The caller's stores. Until GetAccessibleInterfaces sends `covers` (Dev B), they are taken from the
  // machines the caller can see, so a store with no machine yet is missing from the list.
  const all = useLoad(() => maintenanceApi.getMachineStatuses(), []);
  const [storeId, setStoreId] = useState(null);
  const [machineType, setMachineType] = useState(MACHINE_TYPES[0]);
  const [since, setSince] = useState(localDate());
  const [limit, setLimit] = useState('');
  const [unit, setUnit] = useState('days');
  const { error, saving, run } = useSave(onDone);

  if (all.loading && !all.data) return <Loading label="Loading your stores…" />;
  if (!all.data) return <ErrorBanner error={all.error} onRetry={all.reload} />;
  const names = {};
  all.data.machines.forEach((m) => {
    names[m.storeId] = m.storeName;
  });
  (covers?.stores || []).forEach((store) => {
    names[store.id] = store.name;
  });
  const storeIds = Object.keys(names).sort((a, b) => names[a].localeCompare(names[b]));
  const chosen = storeId || storeIds[0];

  const save = () =>
    run(async () => {
      const body = { storeId: chosen, machineType, operationalSince: since.trim() };
      if (limit.trim()) body.maxWarningDuration = Math.round(Number(limit) * LIMIT_UNITS[unit]);
      await maintenanceApi.addMachine(body);
      return `Added a ${titleCase(machineType).toLowerCase()} at ${names[chosen]}.`;
    });
  return (
    <View style={styles.form}>
      <SectionTitle>Add a machine</SectionTitle>
      <Muted>Store</Muted>
      <ChipRow options={storeIds} value={chosen} onChange={setStoreId} format={(id) => names[id]} />
      <Muted>Machine type</Muted>
      <ChipRow options={MACHINE_TYPES} value={machineType} onChange={setMachineType} format={titleCase} />
      <TextField label="Running since (YYYY-MM-DD)" value={since} onChangeText={setSince} autoCapitalize="none" />
      <TextField
        label="Longest time it may run in warning (leave empty for 90 days)"
        value={limit}
        onChangeText={setLimit}
        keyboardType="numeric"
      />
      <ChipRow options={Object.keys(LIMIT_UNITS)} value={unit} onChange={setUnit} format={titleCase} />
      <ErrorBanner error={error} />
      <Button title="Add machine" onPress={save} loading={saving} disabled={!chosen} />
      <Button title="Cancel" variant="link" onPress={onCancel} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  machine: { paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, gap: spacing.xs },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  form: { gap: spacing.sm, padding: spacing.md, backgroundColor: colors.surface, borderRadius: 8 },
});
