// Placeholder for the staff dashboards (Sprint 2). The dashboard button in the navigation bar opens
// this page with `dashboard` set to one of the user's dashboards (navigation/dashboards.js).
// The pre-refactor ManagerDash and AdminDash pages called endpoints that no longer exist; their code
// is on `master` for reference.
import React from 'react';

import { Card, Muted, SectionTitle, Title } from '../components/Card';
import { EmptyState } from '../components/Feedback';
import Screen from '../components/Screen';
import { useAuth } from '../context/AuthContext';
import { dashboardsFor } from '../navigation/dashboards';
import { titleCase } from '../utils/format';

export default function StaffHomeScreen({ route }) {
  const { user } = useAuth();
  const dashboards = dashboardsFor(user?.role);
  const dashboard = dashboards.find((d) => d.key === route.params?.dashboard) || dashboards[0];

  if (!dashboard) {
    return (
      <Screen>
        <EmptyState title="No staff dashboard" message="Your account doesn't have a staff dashboard." />
      </Screen>
    );
  }
  return (
    <Screen>
      <Title>{dashboard.title}</Title>
      <Muted>Signed in as {titleCase(user.role)}. This dashboard is coming in Sprint 2.</Muted>
      <Card>
        <SectionTitle>What it will show</SectionTitle>
        <Muted>{dashboard.description}</Muted>
      </Card>
      <Muted>Until then, staff can browse data in the Django admin at /admin/.</Muted>
    </Screen>
  );
}
