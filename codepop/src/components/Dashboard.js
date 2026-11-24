// Shared layout for staff dashboards (LLD "Dashboard layout" and "Navigation and access").
//   StaffPage    checks the account may open the page, then shows which stores or region it covers.
//   PanelGrid    lays out panels: two columns on wide screens, stacked cards on phones. Each panel starts
//                collapsed; its title (with an arrow) opens and closes it.
//   Panel files  belong to their owners. Each one is a component that receives { covers }, and only its
//                owner edits it. A panel that throws shows an error in its own card, not a blank dashboard.
import { MaterialCommunityIcons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';

import { useAccessibleInterfaces } from '../hooks/useAccessibleInterfaces';
import { colors, spacing } from '../theme';
import Button from './Button';
import { Card, Muted, Title } from './Card';
import { EmptyState, ErrorBanner, Loading, Notice } from './Feedback';
import Screen from './Screen';
import { Text } from './Text';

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
      {panels.map(({ key, title, component }) => (
        <CollapsiblePanel
          key={key}
          title={title}
          component={component}
          covers={covers}
          style={twoColumns ? styles.half : styles.full}
        />
      ))}
    </View>
  );
}

// One panel card. It starts closed, and its content is only mounted (so its data is only loaded) the first
// time it is opened. Closing it again just hides it, so nothing typed or loaded in it is lost.
// The title is a heading holding a button (the accordion pattern), with its open state announced.
function CollapsiblePanel({ title, component: PanelBody, covers, style }) {
  const [open, setOpen] = useState(false);
  const [everOpened, setEverOpened] = useState(false);
  const toggle = () => {
    setOpen((value) => !value);
    setEverOpened(true);
  };
  return (
    <Card style={style}>
      <View accessibilityRole="header">
        <Pressable
          onPress={toggle}
          accessibilityRole="button"
          accessibilityLabel={title}
          accessibilityState={{ expanded: open }}
          aria-expanded={open}
          accessibilityHint={open ? `Hides the ${title} section` : `Shows the ${title} section`}
          style={({ pressed }) => [styles.panelHeader, pressed && styles.pressed]}
        >
          <MaterialCommunityIcons
            name={open ? 'chevron-down' : 'chevron-right'}
            size={24}
            color={colors.pink}
            aria-hidden
            accessibilityElementsHidden
            importantForAccessibility="no"
          />
          <Text style={styles.panelTitle}>{title}</Text>
        </Pressable>
      </View>
      {everOpened ? (
        <View style={open ? styles.panelBody : styles.hidden}>
          <PanelBoundary title={title}>
            <PanelBody covers={covers} />
          </PanelBoundary>
        </View>
      ) : null}
    </Card>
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
  // flex-start: a closed panel stays short instead of stretching to an open neighbor's height.
  grid: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'flex-start', gap: spacing.md },
  full: { width: '100%' },
  half: { flexBasis: '48%', flexGrow: 1 },
  panelHeader: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs, minHeight: 44 },
  panelTitle: { fontSize: 18, fontWeight: '700', color: colors.text },
  pressed: { opacity: 0.6 },
  panelBody: { gap: spacing.sm },
  hidden: { display: 'none' },
});
