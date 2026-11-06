// Placeholder for the role dashboards (Sprint 2). The pre-refactor ManagerDash and AdminDash pages
// called endpoints that no longer exist; their code is on `master` for reference.
import React from 'react';

import { Card, Muted, SectionTitle, Title } from '../components/Card';
import Screen from '../components/Screen';
import { useAuth } from '../context/AuthContext';
import { titleCase } from '../utils/format';

const DASHBOARDS = [
  ['Manager dashboard', 'Inventory levels, order flow, coolers, machine status, revenue, refunds'],
  ['Admin / super admin dashboard', 'Accounts and staff assignments within your scope'],
  ['Logistics dashboard', 'Regional stock, supply usage CSV import, forecasts, supply schedules'],
  ['Repair dashboard', 'Machine statuses, maintenance CSV import, repair routes'],
];

export default function StaffHomeScreen() {
  const { user } = useAuth();
  return (
    <Screen>
      <Title>Staff tools</Title>
      <Muted>Signed in as {titleCase(user?.role)}. These dashboards are planned for Sprint 2.</Muted>
      {DASHBOARDS.map(([name, description]) => (
        <Card key={name}>
          <SectionTitle>{name}</SectionTitle>
          <Muted>{description}</Muted>
        </Card>
      ))}
      <Muted>Until then, staff can browse data in the Django admin at /admin/.</Muted>
    </Screen>
  );
}
