import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';

import * as catalogApi from '../../api/catalog';
import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { SectionTitle } from '../../components/Card';
import DrinkCard from '../../components/DrinkCard';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { useCart } from '../../context/CartContext';
import { useSelectedStore } from '../../context/StoreContext';

export default function FavoritesScreen({ navigation }) {
  const { store } = useSelectedStore();
  const { addDrink } = useCart();
  const [drinks, setDrinks] = useState(null);
  const [error, setError] = useState(null);
  const [added, setAdded] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const fav = await usersApi.getFavoriteDrinks();
      // Check availability at the selected store (Requirements: tell the user before they pay).
      if (store && fav.drinks.length) {
        const menu = await catalogApi.getMenu(store.id, fav.drinks.map((d) => d.id));
        const known = new Map(menu.drinks.map((d) => [d.id, d]));
        setDrinks(fav.drinks.map((d) => known.get(d.id) || d));
      } else {
        setDrinks(fav.drinks);
      }
    } catch (err) {
      setError(err);
    }
  }, [store]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const remove = async (drink) => {
    try {
      await usersApi.removeFavoriteDrink(drink.id);
      await load();
    } catch (err) {
      setError(err);
    }
  };

  return (
    <Screen onRefresh={load} refreshing={false}>
      <SectionTitle>Favorites</SectionTitle>
      {added ? <Notice tone="success">Added {added} to your cart.</Notice> : null}
      <ErrorBanner error={error} onRetry={load} />
      {!drinks && !error ? <Loading /> : null}
      {drinks && !drinks.length ? (
        <EmptyState title="No favorites yet" message="Tap ♡ Save on any drink to keep it here." />
      ) : null}
      {(drinks || []).map((drink) => (
        <DrinkCard
          key={drink.id}
          drink={drink}
          isFavorite
          onFavorite={() => remove(drink)}
          actions={
            <Button
              title="Reorder"
              disabled={drink.isAvailable === false}
              onPress={() => {
                addDrink(drink);
                setAdded(drink.name);
              }}
            />
          }
        />
      ))}
      {added ? <Button title="Go to cart" variant="secondary" onPress={() => navigation.navigate('Cart')} /> : null}
    </Screen>
  );
}
