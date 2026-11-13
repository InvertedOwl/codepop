// Loading, error, empty, and notice states (LLD "Loading, empty, error, and recovery states").
import React from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';

import { colors, radius, spacing } from '../theme';
import Button from './Button';
import { Text } from './Text';

export function Loading({ label = 'Loading…' }) {
  return (
    <View style={styles.center} accessibilityLiveRegion="polite">
      <ActivityIndicator size="large" color={colors.pink} />
      <Text style={styles.muted}>{label}</Text>
    </View>
  );
}

export function ErrorBanner({ error, onRetry }) {
  if (!error) return null;
  const message = typeof error === 'string' ? error : error.message;
  return (
    <View style={[styles.banner, styles.error]} accessibilityRole="alert">
      <Text style={styles.errorTitle}>Something went wrong</Text>
      <Text style={styles.text}>{message}</Text>
      {onRetry ? <Button title="Try again" variant="link" onPress={onRetry} style={styles.retry} /> : null}
    </View>
  );
}

export function Notice({ children, tone = 'info' }) {
  return (
    <View style={[styles.banner, tone === 'success' ? styles.success : styles.info]} accessibilityRole="text">
      <Text style={styles.text}>{children}</Text>
    </View>
  );
}

export function EmptyState({ title, message, action }) {
  return (
    <View style={styles.center}>
      <Text style={styles.emptyTitle}>{title}</Text>
      {message ? <Text style={[styles.muted, styles.centerText]}>{message}</Text> : null}
      {action}
    </View>
  );
}

const styles = StyleSheet.create({
  center: { alignItems: 'center', justifyContent: 'center', padding: spacing.xl, gap: spacing.sm },
  centerText: { textAlign: 'center' },
  muted: { color: colors.muted, fontSize: 15 },
  banner: { borderRadius: radius.md, padding: spacing.md, gap: spacing.xs, borderLeftWidth: 6 },
  error: { backgroundColor: '#FDECEF', borderLeftColor: colors.red },
  info: { backgroundColor: colors.surface, borderLeftColor: colors.lavender },
  success: { backgroundColor: '#E7F7EF', borderLeftColor: colors.green },
  errorTitle: { color: colors.red, fontWeight: '700', fontSize: 15 },
  text: { color: colors.text, fontSize: 15 },
  retry: { alignSelf: 'flex-start' },
  emptyTitle: { fontSize: 18, fontWeight: '700', color: colors.text },
});
