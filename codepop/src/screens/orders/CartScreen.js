import React from 'react';
import { StyleSheet } from 'react-native';

import Button from '../../components/Button';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { Stepper } from '../../components/Choice';
import { EmptyState } from '../../components/Feedback';
import Screen from '../../components/Screen';
import StoreBar from '../../components/StoreBar';
import { Text } from '../../components/Text';
import { useCart } from '../../context/CartContext';
import { useSelectedStore } from '../../context/StoreContext';
import { colors } from '../../theme';
import { describeIngredients } from '../../utils/drinks';
import { money, titleCase } from '../../utils/format';

export default function CartScreen({ navigation }) {
  const { lines, count, estimatedSubtotal, setQuantity } = useCart();
  const { store } = useSelectedStore();

  if (!lines.length) {
    return (
      <Screen>
        <EmptyState
          title="Your cart is empty"
          message="Add a drink from the menu, build your own, or let the AI pick one."
          action={<Button title="Start a drink" onPress={() => navigation.navigate('Home')} />}
        />
      </Screen>
    );
  }

  return (
    <Screen
      footer={
        <>
          <Row>
            <Text style={styles.total}>Subtotal ({count})</Text>
            <Text style={styles.total}>{money(estimatedSubtotal)}</Text>
          </Row>
          <Muted>Tax is added at checkout.</Muted>
          <Button
            title={store ? 'Checkout' : 'Choose a store to check out'}
            onPress={() => navigation.navigate(store ? 'Checkout' : 'StorePicker')}
          />
        </>
      }
    >
      <StoreBar />
      <SectionTitle>Cart</SectionTitle>
      {lines.map((line) => (
        <Card key={line.key}>
          <Row>
            <Text style={styles.name}>{line.drink.name}</Text>
            <Text style={styles.price}>{money(Number(line.drink.basePrice) * line.quantity)}</Text>
          </Row>
          <Muted>
            {titleCase(line.drink.size)} · {titleCase(line.drink.iceLevel)} ice · {money(line.drink.basePrice)} each
          </Muted>
          <Text style={styles.ingredients}>{describeIngredients(line.drink)}</Text>
          <Row>
            <Stepper label="drinks" value={line.quantity} min={0} max={10} onChange={(n) => setQuantity(line.key, n)} />
            <Button
              title="Edit"
              variant="link"
              onPress={() => navigation.navigate('DrinkDesign', { recipe: line.drink, replaceKey: line.key })}
            />
            <Button title="Remove" variant="link" onPress={() => setQuantity(line.key, 0)} />
          </Row>
        </Card>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  name: { fontSize: 16, fontWeight: '700', color: colors.text, flexShrink: 1 },
  price: { fontSize: 16, fontWeight: '700', color: colors.pinkDark },
  ingredients: { color: colors.text },
  total: { fontSize: 18, fontWeight: '700', color: colors.text },
});
