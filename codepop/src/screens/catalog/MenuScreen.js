// GetMenu: preset drinks with availability at the selected store.
import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';

import * as catalogApi from '../../api/catalog';
import Button from '../../components/Button';
import { SectionTitle } from '../../components/Card';
import DrinkCard from '../../components/DrinkCard';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import StoreBar from '../../components/StoreBar';
import { useCart } from '../../context/CartContext';
import { useSelectedStore } from '../../context/StoreContext';
import useFavorites from '../../hooks/useFavorites';

export default function MenuScreen({ navigation }) {
  const { store } = useSelectedStore();
  const { addDrink } = useCart();
  const { favoriteIds, toggleFavorite, favoritesError } = useFavorites();
  const [drinks, setDrinks] = useState(null);
  const [error, setError] = useState(null);
  const [added, setAdded] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await catalogApi.getMenu(store?.id);
      setDrinks(res.drinks);
    } catch (err) {
      setError(err);
    }
  }, [store?.id]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const add = (drink) => {
    addDrink(drink);
    setAdded(drink.name);
  };

  return (
    <Screen onRefresh={load} refreshing={false}>
      <StoreBar />
      <SectionTitle>Menu</SectionTitle>
      {added ? <Notice tone="success">Added {added} to your cart.</Notice> : null}
      <ErrorBanner error={error || favoritesError} onRetry={load} />
      {!drinks && !error ? <Loading /> : null}
      {drinks && !drinks.length ? <EmptyState title="The menu is empty" /> : null}
      {(drinks || []).map((drink) => (
        <DrinkCard
          key={drink.id}
          drink={drink}
          isFavorite={favoriteIds.has(drink.id)}
          onFavorite={toggleFavorite ? () => toggleFavorite(drink.id) : null}
          actions={
            <>
              <Button title="Add to cart" onPress={() => add(drink)} disabled={drink.isAvailable === false} />
              <Button
                title="Customize"
                variant="secondary"
                onPress={() => navigation.navigate('DrinkDesign', { recipe: drink })}
              />
            </>
          }
        />
      ))}
      {added ? <Button title="Go to cart" variant="secondary" onPress={() => navigation.navigate('Cart')} /> : null}
    </Screen>
  );
}
