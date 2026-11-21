// Repair dashboard: the table of priority repairs (LLD GetMaintenanceSchedule), most urgent first. An open
// visit can be moved (ScheduleMaintenance) or canceled (CancelMaintenance). Owner: Dev E.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as maintenanceApi from '../../../api/maintenance';
import Button from '../../../components/Button';
import { Muted, Row, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { Text } from '../../../components/Text';
import { colors, spacing } from '../../../theme';
import { titleCase } from '../../../utils/format';
import { Badge, STATUS_LABELS, shortDate, useLoad } from '../shared';

const VIEWS = { open: 'Open visits', all: 'All visits' };

export default function ScheduleTab() {
  const [view, setView] = useState('open');
  const list = useLoad(() => maintenanceApi.getMaintenanceSchedule({ includeCompleted: view === 'all' }), [view]);
  const [open, setOpen] = useState(null); // { visitId, form: 'move' | 'cancel' }
  const [saved, setSaved] = useState(null);

  const done = (message) => {
    setOpen(null);
    setSaved(message);
    list.reload();
  };
  const toggle = (visitId, form) => {
    setSaved(null);
    setOpen(open?.visitId === visitId && open.form === form ? null : { visitId, form });
  };

  const visits = list.data?.visits;
  return (
    <View style={styles.wrap}>
      <ChipRow options={Object.keys(VIEWS)} value={view} onChange={setView} format={(key) => VIEWS[key]} />
      {saved ? <Notice tone="success">{saved}</Notice> : null}
      <ErrorBanner error={list.error} onRetry={list.reload} />
      {list.loading && !visits ? <Loading label="Loading visits…" /> : null}
      {visits && !visits.length ? (
        <EmptyState title="No visits" message="Schedule one from the Machines tab." />
      ) : null}
      {visits?.map((visit) => {
        const isOpen = !visit.completedAt && !visit.canceledAt;
        return (
          <View key={visit.id} style={styles.visit}>
            <Row>
              <Text style={styles.date}>{shortDate(visit.scheduledDate)}</Text>
              <VisitBadge visit={visit} />
            </Row>
            <Text style={styles.line}>
              {titleCase(visit.machine.machineType)} · {visit.store.name}
            </Text>
            <Muted>
              {STATUS_LABELS[visit.machine.status] || visit.machine.status}
              {visit.machine.canFillOrders ? '' : ' · not filling orders'}
              {visit.machine.serviceDueBy ? ` · service due ${shortDate(visit.machine.serviceDueBy)}` : ''}
            </Muted>
            <Muted>Assigned to {visit.assignedToUsername || 'nobody yet'}</Muted>
            {visit.notes ? <Text style={styles.line}>{visit.notes}</Text> : null}
            {isOpen ? (
              <View style={styles.actions}>
                <Button title="Move" variant="link" onPress={() => toggle(visit.id, 'move')} />
                <Button title="Cancel visit" variant="link" onPress={() => toggle(visit.id, 'cancel')} />
              </View>
            ) : null}
            {open?.visitId === visit.id && open.form === 'move' ? <MoveForm visit={visit} onDone={done} /> : null}
            {open?.visitId === visit.id && open.form === 'cancel' ? <CancelForm visit={visit} onDone={done} /> : null}
          </View>
        );
      })}
      {visits ? <Button title="Refresh" variant="link" onPress={list.reload} loading={list.loading} /> : null}
    </View>
  );
}

function VisitBadge({ visit }) {
  if (visit.completedAt) return <Badge tone="good">Completed</Badge>;
  if (visit.canceledAt) return <Badge>Canceled</Badge>;
  if (visit.machine.isOverdue) return <Badge tone="bad">Overdue</Badge>;
  return <Badge tone="warn">Open</Badge>;
}

function MoveForm({ visit, onDone }) {
  const [date, setDate] = useState(visit.scheduledDate);
  const [state, setState] = useState({ error: null, saving: false });
  const save = async () => {
    setState({ error: null, saving: true });
    try {
      await maintenanceApi.scheduleMaintenance({
        machineId: visit.machine.id,
        visitId: visit.id,
        scheduledDate: date.trim(),
        assignedToUserId: visit.assignedToUserId,
      });
      onDone(`The visit at ${visit.store.name} moved to ${date.trim()}.`);
    } catch (error) {
      setState({ error, saving: false });
    }
  };
  return (
    <View style={styles.form}>
      <SectionTitle>Move this visit</SectionTitle>
      <TextField label="New date (YYYY-MM-DD)" value={date} onChangeText={setDate} autoCapitalize="none" />
      <ErrorBanner error={state.error} />
      <Button title="Save date" onPress={save} loading={state.saving} />
    </View>
  );
}

function CancelForm({ visit, onDone }) {
  const [reason, setReason] = useState('');
  const [state, setState] = useState({ error: null, saving: false });
  const save = async () => {
    setState({ error: null, saving: true });
    try {
      await maintenanceApi.cancelMaintenance(visit.id, reason.trim());
      onDone(`The visit at ${visit.store.name} was canceled.`);
    } catch (error) {
      setState({ error, saving: false });
    }
  };
  return (
    <View style={styles.form}>
      <SectionTitle>Cancel this visit</SectionTitle>
      <TextField label="Why isn't it needed? (10 to 500 characters)" value={reason} onChangeText={setReason} multiline />
      <ErrorBanner error={state.error} />
      <Button title="Cancel visit" variant="danger" onPress={save} loading={state.saving} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  visit: { paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, gap: 2 },
  date: { fontWeight: '700', fontSize: 16, color: colors.text },
  line: { color: colors.text, fontSize: 15 },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  form: { gap: spacing.sm, padding: spacing.md, backgroundColor: colors.surface, borderRadius: 8 },
});
