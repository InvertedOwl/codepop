// Chips for single or multiple choice. Selected state is shown with a check mark and bold text,
// not color alone (WCAG 1.4.1).
import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { colors, radius, spacing } from '../theme';
import { Text } from './Text';

export function Chip({ label, selected, disabled, onPress, note }) {
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked: Boolean(selected), disabled: Boolean(disabled) }}
      accessibilityLabel={note ? `${label}, ${note}` : label}
      onPress={disabled ? undefined : onPress}
      style={[styles.chip, selected && styles.selected, disabled && styles.disabled]}
    >
      <Text style={[styles.label, selected && styles.selectedLabel, disabled && styles.disabledLabel]}>
        {selected ? '✓ ' : ''}
        {label}
      </Text>
      {note ? <Text style={styles.note}>{note}</Text> : null}
    </Pressable>
  );
}

export function ChipRow({ options, value, onChange, format = (v) => v }) {
  return (
    <View style={styles.row} accessibilityRole="radiogroup">
      {options.map((option) => (
        <Chip key={option} label={format(option)} selected={value === option} onPress={() => onChange(option)} />
      ))}
    </View>
  );
}

export function Stepper({ value, onChange, min = 0, max = 10, label }) {
  return (
    <View style={styles.stepper}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Less ${label}`}
        onPress={() => onChange(Math.max(min, value - 1))}
        style={styles.stepButton}
      >
        <Text style={styles.stepText}>−</Text>
      </Pressable>
      <Text style={styles.stepValue} accessibilityLabel={`${value} ${label}`}>
        {value}
      </Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`More ${label}`}
        onPress={() => onChange(Math.min(max, value + 1))}
        style={styles.stepButton}
      >
        <Text style={styles.stepText}>+</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  chip: {
    minHeight: 40,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radius.pill,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.background,
    justifyContent: 'center',
  },
  selected: { borderColor: colors.pink, backgroundColor: '#FCE7F2' },
  disabled: { backgroundColor: colors.surface, borderStyle: 'dashed' },
  label: { color: colors.text, fontSize: 15 },
  selectedLabel: { fontWeight: '700', color: colors.pinkDark },
  disabledLabel: { color: colors.muted, textDecorationLine: 'line-through' },
  note: { color: colors.muted, fontSize: 12 },
  stepper: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  stepButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    borderWidth: 1.5,
    borderColor: colors.pink,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepText: { color: colors.pink, fontSize: 22, fontWeight: '700' },
  stepValue: { minWidth: 24, textAlign: 'center', fontSize: 17, fontWeight: '700', color: colors.text },
});
