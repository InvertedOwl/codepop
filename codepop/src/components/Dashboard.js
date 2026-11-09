// Shared layout for staff dashboards (LLD "Dashboard layout" and "Navigation and access").
//   StaffPage    checks the account may open the page, then shows which stores or region it covers.
//   PanelGrid    lays out panels: two columns on wide screens, stacked cards on phones.
//   Panel files  belong to their owners. Each one is a component that receives { covers }, and only its
//                owner edits it. A panel that throws shows an error in its own card, not a blank dashboard.
import React from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';

import { useAccessibleInterfaces } from '../hooks/useAccessibleInterfaces';
import { spacing } from '../theme';
import Button from './Button';
import { Card, Muted, SectionTitle, Title } from './Card';
import { EmptyState, ErrorBanner, Loading, Notice } from './Feedback';
import Screen from './Screen';

const TWO_COLUMNS_FROM = 900;

// children: a function (covers) => content, or plain content.
export function StaffPage({ interfaceKey, title, navigation, children }) {
  const { interfaces, loading, error, reload } = useAccessibleInterfaces();
  if (loading) return <Loading label="Checking your access…" />;

  const access = interfaces.find((i) => i.key === interfaceKey);
  let body;
  if (error) {
    body = <ErrorBanner error={error} onRetry={reload} />;
  } else if (!access) {
    // Render nothing protected. The server refuses these requests anyway.
    body = (
      <EmptyState
        title="You don't have access to this page"
        message="Ask an admin if your account should have it."
        action={<Button title="Go to home" variant="secondary" onPress={() => navigation.navigate('Home')} />}
      />
    );
  } else {
    body = (
      <>
        <Coverage covers={access.covers} />
        {typeof children === 'function' ? children(access.covers) : children}
      </>
    );
  }

  return (
    <Screen style={styles.wide}>
      <Title>{title}</Title>
      {body}
    </Screen>
  );
}

// Which stores or region the page covers. Shown on every staff page (LLD).
function Coverage({ covers }) {
  if (!covers) return <Notice>Your store or region assignment is not loaded yet.</Notice>;
  const stores = covers.stores || [];
  if (covers.region) return <Muted>Region: {covers.region.name}</Muted>;
  if (stores.length === 0) return <Notice>No stores are assigned to your account yet.</Notice>;
  return <Muted>{stores.length === 1 ? 'Store' : 'Stores'}: {stores.map((s) => s.name).join(', ')}</Muted>;
}

// panels: [{ key, title, component }] from the modules' routes.js files.
export function PanelGrid({ panels, covers }) {
  const { width } = useWindowDimensions();
  const twoColumns = width >= TWO_COLUMNS_FROM;
  return (
    <View style={styles.grid}>
      {panels.map(({ key, title, component: PanelBody }) => (
        <Card key={key} style={twoColumns ? styles.half : styles.full}>
          <SectionTitle>{title}</SectionTitle>
          <PanelBoundary title={title}>
            <PanelBody covers={covers} />
          </PanelBoundary>
        </Card>
      ))}
    </View>
  );
}

// What an unfinished panel shows. Owners replace it with the real panel.
export function PanelPlaceholder({ children }) {
  return <Muted>Coming soon. {children}</Muted>;
}

class PanelBoundary extends React.Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error) {
    console.error(`Dashboard panel "${this.props.title}" crashed`, error);
  }

  render() {
    if (this.state.error) {
      return (
        <ErrorBanner
          error="This panel couldn't be shown. The rest of the dashboard still works."
          onRetry={() => this.setState({ error: null })}
        />
      );
    }
    return this.props.children;
  }
}

const styles = StyleSheet.create({
  wide: { maxWidth: 1200 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  full: { width: '100%' },
  half: { flexBasis: '48%', flexGrow: 1 },
});
