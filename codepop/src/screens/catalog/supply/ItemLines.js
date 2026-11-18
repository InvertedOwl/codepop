// Pick supply items and a quantity of each (supply requests and new shipments). Owner: Dev D.
// lines: [{ ingredientId, name, unit, quantity }]. `ingredients` is a flat list from getIngredients().
import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import Button from '../../../components/Button';
import { Muted } from '../../../components/Card';
import { Chip } from '../../../components/Choice';
import { Text } from '../../../components/Text';
import TextField from '../../../components/TextField';
import { colors, spacing } from '../../../theme';
import { useNarrow } from './shared';

const SHOW = 8;

export default function ItemLines({ ingredients, lines, onChange, note }) {
  const narrow = useNarrow();
  const [search, setSearch] = useState('');
  const chosen = new Set(lines.map((l) => l.ingredientId));
  const term = search.trim().toLowerCase();
  const matches = term
    ? ingredients.filter((i) => !chosen.has(i.id) && i.name.toLowerCase().includes(term)).slice(0, SHOW)
    : [];

  const add = (ing) => {
    onChange([...lines, { ingredientId: ing.id, name: ing.name, unit: ing.unit, quantity: '' }]);
    setSearch('');
  };
  const setQuantity = (id, quantity) => onChange(lines.map((l) => (l.ingredientId === id ? { ...l, quantity } : l)));
  const remove = (id) => onChange(lines.filter((l) => l.ingredientId !== id));

  return (
    <View style={styles.wrap}>
      <TextField label="Add an item" value={search} onChangeText={setSearch} placeholder="Search, e.g. Vanilla" />
      {matches.length ? (
        <View style={styles.matches}>
          {matches.map((ing) => (
            <Chip key={ing.id} label={ing.name} note={ing.unit} onPress={() => add(ing)} />
          ))}
        </View>
      ) : term ? (
        <Muted>No items match “{search}”.</Muted>
      ) : null}
      {lines.length === 0 ? <Muted>No items yet.{note ? ` ${note}` : ''}</Muted> : null}
      {lines.map((line) => {
        const removeButton = (
          <Button
            title="Remove"
            variant="link"
            onPress={() => remove(line.ingredientId)}
            accessibilityLabel={`Remove ${line.name}`}
          />
        );
        const field = (
          <TextField
            label={narrow ? `Quantity (${line.unit})` : `Quantity of ${line.name} (${line.unit})`}
            accessibilityLabel={`Quantity of ${line.name} (${line.unit})`}
            value={line.quantity}
            onChangeText={(text) => setQuantity(line.ingredientId, text)}
            keyboardType="decimal-pad"
            placeholder="0"
          />
        );
        // Phones: name and Remove on one line, the quantity field full width below it.
        return narrow ? (
          <View key={line.ingredientId} style={styles.narrowLine}>
            <View style={styles.narrowHeader}>
              <Text style={styles.narrowName}>{line.name}</Text>
              {removeButton}
            </View>
            {field}
          </View>
        ) : (
          <View key={line.ingredientId} style={styles.line}>
            <Text style={styles.name}>{line.name}</Text>
            <View style={styles.amount}>{field}</View>
            {removeButton}
          </View>
        );
      })}
    </View>
  );
}

// The lines as the API wants them, or an error message for the first bad quantity.
export function itemsForApi(lines) {
  if (!lines.length) return { error: 'Add at least one item.' };
  for (const line of lines) {
    const n = Number(line.quantity);
    if (!line.quantity || !Number.isFinite(n) || n <= 0) return { error: `Enter a quantity above 0 for ${line.name}.` };
  }
  return { items: lines.map((l) => ({ ingredientId: l.ingredientId, quantity: String(l.quantity).trim() })) };
}

// getIngredients() answers { ingredients: { soda: [...], syrup: [...] } }; flatten it, sorted by name.
export function flattenIngredients(grouped) {
  return Object.values(grouped || {})
    .flat()
    .sort((a, b) => a.name.localeCompare(b.name));
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  matches: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  line: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: spacing.sm,
    flexWrap: 'wrap',
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingTop: spacing.sm,
  },
  name: { flex: 1, minWidth: 120, fontWeight: '700', paddingBottom: spacing.md },
  amount: { width: 180 },
  narrowLine: { borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm, gap: spacing.xs },
  narrowHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
  narrowName: { flex: 1, fontWeight: '700' },
});
