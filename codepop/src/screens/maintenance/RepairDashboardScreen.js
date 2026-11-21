// Repair Schedule Dashboard (LLD "Repair Schedule Dashboard"). Owner: Dev E.
// The server decides which stores the signed-in repair staff member covers.
// TODO(Sprint 3): route optimization (PlanRepairRoute).
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { Card } from '../../components/Card';
import { ChipRow } from '../../components/Choice';
import { StaffPage } from '../../components/Dashboard';
import { spacing } from '../../theme';
import ImportTab from './repair/ImportTab';
import MachinesTab from './repair/MachinesTab';
import ScheduleTab from './repair/ScheduleTab';

const TABS = {
  machines: { title: 'Machines', component: MachinesTab },
  schedule: { title: 'Visits', component: ScheduleTab },
  import: { title: 'Import records', component: ImportTab },
};

export default function RepairDashboardScreen({ navigation }) {
  const [tab, setTab] = useState('machines');
  const Tab = TABS[tab].component;
  return (
    <StaffPage interfaceKey="repair_dashboard" title="Repair schedule" navigation={navigation}>
      {(covers) => (
        <View style={styles.wrap}>
          <ChipRow options={Object.keys(TABS)} value={tab} onChange={setTab} format={(key) => TABS[key].title} />
          <Card>
            <Tab covers={covers} />
          </Card>
        </View>
      )}
    </StaffPage>
  );
}

const styles = StyleSheet.create({ wrap: { gap: spacing.md } });
