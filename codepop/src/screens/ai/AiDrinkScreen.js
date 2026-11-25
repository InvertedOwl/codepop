// GenerateDrink: the AI suggests an unsaved recipe. The drink is only saved (CreateCustomDrink)
// when the customer adds it to the cart or favorites it, so regenerating never fills the database.
import React, { useCallback, useEffect, useState } from 'react';
import { StyleSheet } from 'react-native';

import { ApiError } from '../../api/client';
import * as aiApi from '../../api/ai';
import * as catalogApi from '../../api/catalog';
import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { Card, Muted, SectionTitle } from '../../components/Card';
import { ChipRow } from '../../components/Choice';
import DrinkCard from '../../components/DrinkCard';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import StoreBar from '../../components/StoreBar';
import { Text } from '../../components/Text';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useSelectedStore } from '../../context/StoreContext';
import { colors } from '../../theme';
import { ICE_LEVELS, SIZES, toCreateDrinkBody } from '../../utils/drinks';
import { money, titleCase } from '../../utils/format';

export default function AiDrinkScreen({ navigation }) {
  const { store } = useSelectedStore();
  const { isSignedIn } = useAuth();
  const { addDrink } = useCart();
  const [size, setSize] = useState('medium');
  const [iceLevel, setIceLevel] = useState('medium');
  const [recipe, setRecipe] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const generate = useCallback(async () => {
    if (!store) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      setRecipe(await aiApi.generateDrink(store.id, size, iceLevel));
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 429
          ? 'You’re generating drinks very fast. Wait a minute and try again.'
          : err,
      );
    } finally {
      setBusy(false);
    }
  }, [store, size, iceLevel]);

  useEffect(() => {
    if (store && !recipe) generate();
  }, [store]); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async () => catalogApi.createCustomDrink(toCreateDrinkBody(recipe, 'ai_generated'));

  const addToCart = async () => {
    setBusy(true);
    try {
      const drink = await save();
      addDrink(drink);
      setNotice(`Added ${drink.name} to your cart.`);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const favorite = async () => {
    setBusy(true);
    try {
      const drink = await save();
      await usersApi.addFavoriteDrink(drink.id);
      setNotice(`Saved ${drink.name} to your favorites.`);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  if (!store) {
    return (
      <Screen>
        <EmptyState
          title="Pick a store first"
          message="The AI only suggests drinks your store can make right now."
          action={<Button title="Choose a store" onPress={() => navigation.navigate('StorePicker')} />}
        />
      </Screen>
    );
  }

  return (
    <Screen>
      <StoreBar />
      <SectionTitle>AI drink</SectionTitle>
      {!isSignedIn ? (
        <Notice>Create an account for drinks picked for your taste. Guests get this store’s popular flavors.</Notice>
      ) : null}
      <Card>
        <Muted>Size</Muted>
        <ChipRow options={SIZES} value={size} onChange={setSize} format={titleCase} />
        <Muted>Ice</Muted>
        <ChipRow options={ICE_LEVELS} value={iceLevel} onChange={setIceLevel} format={titleCase} />
      </Card>
      <ErrorBanner error={error} onRetry={generate} />
      {notice ? <Notice tone="success">{notice}</Notice> : null}
      {busy && !recipe ? <Loading label="Mixing something up…" /> : null}
      {recipe ? (
        <>
          <Text style={styles.reason}>{recipe.reason}</Text>
          <DrinkCard
            drink={{ ...recipe, basePrice: recipe.estimatedPrice }}
            actions={
              <>
                <Button title="Add to cart" onPress={addToCart} loading={busy} />
                <Button
                  title="Customize"
                  variant="secondary"
                  onPress={() => navigation.navigate('DrinkDesign', { recipe, source: 'ai_generated' })}
                />
              </>
            }
            footer={<Muted>Estimated {money(recipe.estimatedPrice)}. The final price is set when you add it.</Muted>}
          />
          {isSignedIn ? <Button title="♡ Save to favorites" variant="link" onPress={favorite} /> : null}
        </>
      ) : null}
      <Button title={recipe ? 'Try another' : 'Generate a drink'} variant="secondary" onPress={generate} loading={busy} />
      {notice ? <Button title="Go to cart" onPress={() => navigation.navigate('Cart')} /> : null}
      {isSignedIn ? <Recommended storeId={store.id} navigation={navigation} /> : null}
    </Screen>
  );
}

// LLD GetRecommendations: drinks this store can make now, picked from the customer's tastes and history.
// Each one says why it was picked. Opening one loads it in Drink Design, where nothing is added until they choose.
function Recommended({ storeId, navigation }) {
  const [state, setState] = useState({ loading: true, drinks: null, error: null });
  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const { drinks } = await aiApi.getRecommendations(storeId, 5);
      setState({ loading: false, drinks, error: null });
    } catch (error) {
      setState((s) => ({ ...s, loading: false, error }));
    }
  }, [storeId]);
  useEffect(() => {
    load();
  }, [load]);

  return (
    <>
      <SectionTitle>Recommended for you</SectionTitle>
      {state.loading && !state.drinks ? <Loading label="Finding drinks you'll like…" /> : null}
      <ErrorBanner error={state.error} onRetry={load} />
      {state.drinks && !state.drinks.length ? (
        <Muted>Nothing to recommend at this store right now. Generate a drink above, or build your own.</Muted>
      ) : null}
      {state.drinks?.map((drink) => (
        <DrinkCard
          key={drink.id}
          drink={drink}
          footer={<Text style={styles.why}>{drink.reason}</Text>}
          actions={
            <Button
              title="Open"
              variant="secondary"
              accessibilityLabel={`Open ${drink.name} in Drink Design`}
              onPress={() => navigation.navigate('DrinkDesign', { recipe: drink })}
            />
          }
        />
      ))}
    </>
  );
}

const styles = StyleSheet.create({
  reason: { color: colors.pinkDark, fontWeight: '700', fontSize: 16 },
  why: { color: colors.pinkDark, fontWeight: '600' },
});
