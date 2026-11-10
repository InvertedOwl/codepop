// Staff launcher: one entry for each dashboard the account may open (LLD GetAccessibleInterfaces).
import React from 'react';

import Button from '../../components/Button';
import { Card, Muted, SectionTitle, Title } from '../../components/Card';
import { EmptyState, ErrorBanner, Loading } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { useAuth } from '../../context/AuthContext';
import { useAccessibleInterfaces } from '../../hooks/useAccessibleInterfaces';
import { titleCase } from '../../utils/format';

export default function StaffHomeScreen({ navigation }) {
  const { user } = useAuth();
  const { interfaces, loading, error, reload } = useAccessibleInterfaces();
  if (loading) return <Loading label="Loading your staff tools…" />;

  return (
    <Screen>
      <Title>Staff tools</Title>
      <Muted>Signed in as {titleCase(user?.role)}.</Muted>
      <ErrorBanner error={error} onRetry={reload} />
      {!error && interfaces.length === 0 ? (
        <EmptyState title="No staff tools" message="Your account doesn't have a staff role." />
      ) : null}
      {interfaces.map((i) => (
        <Card key={i.key}>
          <SectionTitle>{i.title}</SectionTitle>
          <Muted>{i.description}</Muted>
          <Button title={`Open ${i.title.toLowerCase()}`} onPress={() => navigation.navigate(i.route)} />
        </Card>
      ))}
      <Muted>While the dashboards are being built, staff can browse data in the Django admin at /admin/.</Muted>
    </Screen>
  );
}
