import React from 'react';
import { ActivityIndicator, Pressable, StyleSheet } from 'react-native';

import { colors, radius, spacing } from '../theme';
import { Text } from './Text';

// variant: "primary" | "secondary" | "danger" | "link"
export default function Button({
  title,
  onPress,
  variant = 'primary',
  disabled,
  loading,
  accessibilityLabel,
  accessibilityHint,
  style,
}) {
  const inactive = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel || title}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: Boolean(inactive), busy: Boolean(loading) }}
      onPress={inactive ? undefined : onPress}
      style={({ pressed }) => [
        styles.base,
        styles[variant],
        inactive && styles.disabled,
        pressed && !inactive && styles.pressed,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={variant === 'primary' || variant === 'danger' ? '#fff' : colors.pink} />
      ) : (
        <Text style={[styles.text, styles[`${variant}Text`], inactive && styles.disabledText]}>{title}</Text>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: 48,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.lg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primary: { backgroundColor: colors.pink },
  secondary: { backgroundColor: colors.background, borderWidth: 2, borderColor: colors.pink },
  danger: { backgroundColor: colors.red },
  link: { minHeight: 40, paddingHorizontal: spacing.sm },
  pressed: { opacity: 0.8 },
  disabled: { backgroundColor: colors.disabled, borderColor: colors.disabled },
  text: { fontSize: 16, fontWeight: '700' },
  primaryText: { color: '#fff' },
  secondaryText: { color: colors.pink },
  dangerText: { color: '#fff' },
  linkText: { color: colors.pink, textDecorationLine: 'underline' },
  disabledText: { color: '#fff' },
});
