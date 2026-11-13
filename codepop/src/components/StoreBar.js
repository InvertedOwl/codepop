// "Ordering from <store> · Change" shown on ordering screens.
import { useNavigation } from '@react-navigation/native';
import React from 'react';
import { Pressable, StyleSheet } from 'react-native';

import { useSelectedStore } from '../context/StoreContext';
import { colors, radius, spacing } from '../theme';
import { Text } from './Text';

export default function StoreBar() {
  const navigation = useNavigation();
  const { store } = useSelectedStore();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={store ? `Ordering from ${store.name}. Change store` : 'Choose a store'}
      onPress={() => navigation.navigate('StorePicker')}
      style={styles.bar}
    >
      <Text style={styles.text} numberOfLines={1}>
        {store ? `📍 ${store.name}${store.isOpenNow ? '' : ' (closed now)'}` : '📍 Choose a store to see what’s available'}
      </Text>
      <Text style={styles.change}>Change</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    gap: spacing.sm,
  },
  text: { flex: 1, color: colors.text, fontWeight: '600' },
  change: { color: colors.pink, fontWeight: '700' },
});
