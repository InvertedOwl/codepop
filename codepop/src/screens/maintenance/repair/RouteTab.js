// Repair dashboard: plan one workday (LLD PlanRepairRoute). The server picks the visits, orders the stops to
// cut driving time, and says which stops have to be made that day. Saving moves the visits to that day.
// TODO(Sprint 3): start the route from the phone's location (startLatitude, startLongitude). Owner: Dev E.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as maintenanceApi from '../../../api/maintenance';
import Button from '../../../components/Button';
import { Muted, Row, SectionTitle } from '../../../components/Card';
import { ErrorBanner, Notice } from '../../../components/Feedback';
import TextField from '../../../components/TextField';
import { Text } from '../../../components/Text';
import { colors, spacing } from '../../../theme';
import { titleCase } from '../../../utils/format';
import { Badge, STATUS_LABELS, localDate, shortDate } from '../shared';

// 95 -> "1 h 35 min", 40 -> "40 min".
function duration(minutes) {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (!hours) return `${rest} min`;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

export default function RouteTab() {
  const [date, setDate] = useState(localDate());
  const [state, setState] = useState({ route: null, error: null, loading: false, saved: false });

  const plan = async (save) => {
    setState((s) => ({ ...s, error: null, loading: true, saved: false }));
    try {
      const route = await maintenanceApi.planRepairRoute({ date: date.trim(), save });
      setState({ route, error: null, loading: false, saved: save });
    } catch (error) {
      setState((s) => ({ ...s, error, loading: false }));
    }
  };

  const route = state.route;
  return (
    <View style={styles.wrap}>
      <SectionTitle>Plan a workday</SectionTitle>
      <Muted>
        Lists your stops in the order that cuts driving time. Stops that can't wait are always included. Others are
        added while the day stays within 8 hours.
      </Muted>
      <TextField label="Day to plan (YYYY-MM-DD)" value={date} onChangeText={setDate} autoCapitalize="none" />
      <Button title="Plan my day" onPress={() => plan(false)} loading={state.loading} />
      <ErrorBanner error={state.error} />

      {route ? (
        <View style={styles.wrap}>
          {state.saved ? <Notice tone="success">Saved. These visits are now set for {shortDate(route.date)}.</Notice> : null}
          {route.warning ? <Notice>{route.warning}</Notice> : null}
          <Text style={styles.summary}>
            {route.stops.length} stop{route.stops.length === 1 ? '' : 's'} · {duration(route.totalWorkingMinutes)} in
            all · {duration(route.totalTravelMinutes)} of driving
          </Text>
          {route.stops.map((stop, index) => (
            <View key={stop.store.id} style={styles.stop}>
              <Row>
                <Text style={styles.name}>
                  {index + 1}. {stop.store.name}
                </Text>
                <Badge tone={stop.isRequired ? 'bad' : 'neutral'}>{stop.isRequired ? 'Has to be today' : 'If time allows'}</Badge>
              </Row>
              <Muted>{stop.store.address}</Muted>
              <Text style={styles.line}>
                {stop.arrivalAfterMinutes
                  ? `${duration(stop.travelMinutes)} drive · arrive ${duration(stop.arrivalAfterMinutes)} into the day`
                  : 'First stop of the day'}{' '}
                · {duration(stop.minutesOnSite)} on site
              </Text>
              {stop.visits.map((visit) => (
                <Muted key={visit.id}>
                  {titleCase(visit.machine.machineType)}: {STATUS_LABELS[visit.machine.status] || visit.machine.status}
                  {visit.machine.serviceDueBy ? ` · service due ${shortDate(visit.machine.serviceDueBy)}` : ''}
                </Muted>
              ))}
            </View>
          ))}
          {route.visitsLeftOut.length ? (
            <View style={styles.wrap}>
              <SectionTitle>Did not fit in the day</SectionTitle>
              {route.visitsLeftOut.map((visit) => (
                <Muted key={visit.id}>
                  {titleCase(visit.machine.machineType)} · {visit.store.name} · planned for {shortDate(visit.scheduledDate)}
                </Muted>
              ))}
            </View>
          ) : null}
          {state.saved ? null : (
            <Button
              title={`Move these visits to ${shortDate(route.date)}`}
              variant="secondary"
              onPress={() => plan(true)}
              loading={state.loading}
            />
          )}
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  summary: { fontWeight: '700', fontSize: 16, color: colors.text },
  stop: { paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, gap: 2 },
  name: { fontWeight: '700', fontSize: 16, color: colors.text, flexShrink: 1 },
  line: { color: colors.text, fontSize: 15 },
});
