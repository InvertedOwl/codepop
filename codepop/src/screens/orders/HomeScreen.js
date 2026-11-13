// Home Page (LLD): the popular-drink carousel, the Generate Drink button, and links to Create Drink
// and the Menu. The logo/account
// header and the navigation bar come from AppShell.
import React from 'react';
import { StyleSheet, View } from 'react-native';

import Button from '../../components/Button';
import DrinkCarousel, { DrinkCarouselPlaceholder } from '../../components/DrinkCarousel';
import { EmptyState, ErrorBanner } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { useAuth } from '../../context/AuthContext';
import { useSelectedStore } from '../../context/StoreContext';
import usePopularDrinks from '../../hooks/usePopularDrinks';
import { spacing } from '../../theme';

export default function HomeScreen({ navigation }) {
  const { store } = useSelectedStore();
  const { user } = useAuth();
  // LLD: trends come from the customer's store; until they pick one, use their account's home store.
  const { drinks, error, reload } = usePopularDrinks(store?.id || user?.homeStoreId);

  // Details opens Drink Design with the recipe; nothing is added to the cart until the customer says so.
  const openDrink = (drink) => navigation.navigate('DrinkDesign', { recipe: drink });

  let carousel;
  if (error) carousel = <ErrorBanner error={error} onRetry={reload} />;
  else if (!drinks) carousel = <DrinkCarouselPlaceholder />;
  else if (!drinks.length) {
    carousel = (
      <EmptyState title="No popular drinks yet" message="Create your own while we wait for the first favorites." />
    );
  } else carousel = <DrinkCarousel drinks={drinks} onOpen={openDrink} />;

  return (
    <Screen onRefresh={reload} refreshing={false} style={styles.content}>
      {carousel}
      <View style={styles.actions}>
        <Button title="Generate Drink" onPress={() => navigation.navigate('AiDrink')} style={styles.action} />
        <Button
          title="Create Drink"
          variant="secondary"
          onPress={() => navigation.navigate('DrinkDesign')}
          style={styles.action}
        />
        <Button
          title="Browse Menu"
          variant="secondary"
          onPress={() => navigation.navigate('Menu')}
          style={styles.action}
        />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  content: { paddingTop: spacing.lg, gap: spacing.lg },
  actions: { alignItems: 'center', gap: spacing.sm + 4 },
  action: { width: '100%', maxWidth: 260 },
});
