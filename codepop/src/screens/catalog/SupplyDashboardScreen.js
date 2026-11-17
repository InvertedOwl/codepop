// Supply Dashboard (LLD "Supply Dashboard"; the plan calls it the logistics dashboard). Owner: Dev D.
// The region, its hub, and the stores come from the server (getSupplyLocations), which decides scope.
// Auto Route (the hub-or-supplier recommendation) is a Sprint 3 Could Have; manual routing is under Shipments.
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as catalogApi from '../../api/catalog';
import { Card, Muted } from '../../components/Card';
import { ChipRow } from '../../components/Choice';
import { ErrorBanner, Loading } from '../../components/Feedback';
import { StaffPage } from '../../components/Dashboard';
import { spacing } from '../../theme';
import ForecastTab from './supply/ForecastTab';
import ImportTab from './supply/ImportTab';
import SchedulesTab from './supply/SchedulesTab';
import ShipmentsTab from './supply/ShipmentsTab';
import StockTab from './supply/StockTab';
import { useLoad } from './supply/shared';

const TABS = {
  stock: { title: 'Stock', component: StockTab },
  shipments: { title: 'Shipments', component: ShipmentsTab },
  schedules: { title: 'Schedules', component: SchedulesTab },
  import: { title: 'Usage import', component: ImportTab },
  forecast: { title: 'Forecast', component: ForecastTab },
};

export default function SupplyDashboardScreen({ navigation }) {
  return (
    <StaffPage interfaceKey="supply_dashboard" title="Supply dashboard" navigation={navigation}>
      <SupplyDashboard />
    </StaffPage>
  );
}

function SupplyDashboard() {
  const locations = useLoad(() => catalogApi.getSupplyLocations(), []);
  const [tab, setTab] = useState('stock');
  if (locations.loading && !locations.data) return <Loading label="Loading your region…" />;
  if (locations.error) return <ErrorBanner error={locations.error} onRetry={locations.reload} />;
  const data = locations.data;
  const homeHub = data.hubs.find((h) => h.inYourRegion);
  const Tab = TABS[tab].component;
  return (
    <View style={styles.wrap}>
      <Muted>
        {data.region ? `Region ${data.region.name}` : 'Every region'}
        {homeHub ? ` · ${homeHub.name}` : ''} · {data.stores.length} store{data.stores.length === 1 ? '' : 's'}
      </Muted>
      <ChipRow options={Object.keys(TABS)} value={tab} onChange={setTab} format={(key) => TABS[key].title} />
      <Card>
        <Tab locations={data} />
      </Card>
    </View>
  );
}

const styles = StyleSheet.create({ wrap: { gap: spacing.md } });
