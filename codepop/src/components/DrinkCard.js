import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { colors, spacing } from '../theme';
import { describeIngredients } from '../utils/drinks';
import { money, titleCase } from '../utils/format';
import { Card, Muted, Row } from './Card';
import { Text } from './Text';

export default function DrinkCard({ drink, actions, onFavorite, isFavorite, footer }) {
  const unavailable = drink.isAvailable === false;
  return (
    <Card style={unavailable && styles.unavailable}>
      <Row>
        <Text style={styles.name}>{drink.name}</Text>
        {drink.basePrice ? <Text style={styles.price}>{money(drink.basePrice)}</Text> : null}
      </Row>
      <Muted>
        {titleCase(drink.size)} · {titleCase(drink.iceLevel)} ice
      </Muted>
      <Text style={styles.ingredients}>{describeIngredients(drink)}</Text>
      {unavailable ? <Text style={styles.warning}>Not available at this store right now</Text> : null}
      <View style={styles.actions}>
        {actions}
        {onFavorite ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={isFavorite ? `Remove ${drink.name} from favorites` : `Save ${drink.name} to favorites`}
            onPress={onFavorite}
            style={styles.heart}
          >
            <Text style={styles.heartText}>{isFavorite ? '♥ Saved' : '♡ Save'}</Text>
          </Pressable>
        ) : null}
      </View>
      {footer}
    </Card>
  );
}

const styles = StyleSheet.create({
  unavailable: { backgroundColor: colors.surface },
  name: { fontSize: 17, fontWeight: '700', color: colors.text, flexShrink: 1 },
  price: { fontSize: 16, fontWeight: '700', color: colors.pinkDark },
  ingredients: { color: colors.text, fontSize: 14 },
  warning: { color: colors.red, fontWeight: '600' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  heart: { minHeight: 40, justifyContent: 'center', paddingHorizontal: spacing.sm },
  heartText: { color: colors.pink, fontWeight: '700', fontSize: 15 },
});
