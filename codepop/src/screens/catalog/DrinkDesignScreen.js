// Manual drink creation (Requirements: layered soda / ice / syrup + pumps / cream / add-ins).
// Also used to edit a menu drink, an AI recipe, or a drink already in the cart. Drinks are never
// edited on the server: saving creates a new drink (LLD CreateCustomDrink).
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as catalogApi from '../../api/catalog';
import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { Chip, ChipRow, Stepper } from '../../components/Choice';
import { ErrorBanner, Loading } from '../../components/Feedback';
import Screen from '../../components/Screen';
import StoreBar from '../../components/StoreBar';
import { Text } from '../../components/Text';
import TextField from '../../components/TextField';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useSelectedStore } from '../../context/StoreContext';
import { colors, spacing } from '../../theme';
import { ICE_LEVELS, SIZES, standardAmount } from '../../utils/drinks';
import { titleCase } from '../../utils/format';

const CREAM_LEVELS = { light: 0.5, regular: 1, extra: 1.5 };
const MAX_SYRUPS = 4;

function fromRecipe(recipe) {
  const state = { sodaId: null, syrups: {}, creamId: null, creamLevel: 'regular', addIns: [] };
  for (const item of recipe?.ingredients || []) {
    if (item.category === 'soda' && !state.sodaId) state.sodaId = item.ingredientId;
    if (item.category === 'syrup') state.syrups[item.ingredientId] = Math.max(1, Math.round(Number(item.amount)));
    if (item.category === 'cream') state.creamId = item.ingredientId;
    if (item.category === 'add_in') state.addIns.push(item.ingredientId);
  }
  return state;
}

export default function DrinkDesignScreen({ navigation, route }) {
  const { recipe, source = 'manual', replaceKey } = route.params || {};
  const { store } = useSelectedStore();
  const { isSignedIn } = useAuth();
  const { addDrink, replaceDrink } = useCart();

  const [ingredients, setIngredients] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [size, setSize] = useState(recipe?.size || 'medium');
  const [iceLevel, setIceLevel] = useState(recipe?.iceLevel || 'medium');
  const [name, setName] = useState(recipe && replaceKey ? recipe.name : '');
  const [choice, setChoice] = useState(() => fromRecipe(recipe));
  const [saveFavorite, setSaveFavorite] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      const res = await catalogApi.getIngredients(store?.id);
      setIngredients(res.ingredients);
    } catch (err) {
      setLoadError(err);
    }
  }, [store?.id]);

  useEffect(() => {
    load();
  }, [load]);

  const byId = useMemo(() => {
    const map = {};
    Object.values(ingredients || {}).flat().forEach((i) => (map[i.id] = i));
    return map;
  }, [ingredients]);

  const unavailablePicked = useMemo(() => {
    const picked = [choice.sodaId, ...Object.keys(choice.syrups), choice.creamId, ...choice.addIns].filter(Boolean);
    return picked.filter((id) => byId[id] && byId[id].isAvailable === false).map((id) => byId[id].name);
  }, [choice, byId]);

  const toggleSyrup = (id) =>
    setChoice((c) => {
      const syrups = { ...c.syrups };
      if (syrups[id]) delete syrups[id];
      else if (Object.keys(syrups).length < MAX_SYRUPS) syrups[id] = 2;
      return { ...c, syrups };
    });

  const toggleAddIn = (id) =>
    setChoice((c) => ({
      ...c,
      addIns: c.addIns.includes(id) ? c.addIns.filter((x) => x !== id) : [...c.addIns, id],
    }));

  const body = () => ({
    name: name.trim() || undefined,
    size,
    iceLevel,
    source,
    ingredients: [
      { ingredientId: choice.sodaId, amount: String(standardAmount('soda', size)) },
      ...Object.entries(choice.syrups).map(([id, pumps]) => ({ ingredientId: id, amount: String(pumps) })),
      ...(choice.creamId
        ? [{ ingredientId: choice.creamId, amount: String(standardAmount('cream', size) * CREAM_LEVELS[choice.creamLevel]) }]
        : []),
      ...choice.addIns.map((id) => ({ ingredientId: id, amount: String(standardAmount('add_in', size)) })),
    ],
  });

  const submit = async () => {
    if (!choice.sodaId) {
      setError('Pick a soda to start your drink.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const drink = await catalogApi.createCustomDrink(body());
      if (saveFavorite) await usersApi.addFavoriteDrink(drink.id);
      if (replaceKey) replaceDrink(replaceKey, drink);
      else addDrink(drink);
      navigation.navigate('Cart');
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  if (!ingredients) {
    return (
      <Screen>
        <ErrorBanner error={loadError} onRetry={load} />
        {!loadError ? <Loading label="Loading ingredients…" /> : null}
      </Screen>
    );
  }

  const option = (ing, selected, onPress) => (
    <Chip
      key={ing.id}
      label={ing.name}
      selected={selected}
      disabled={ing.isAvailable === false && !selected}
      note={ing.isAvailable === false ? 'out of stock' : ing.allergens ? `contains ${ing.allergens}` : undefined}
      onPress={onPress}
    />
  );

  return (
    <Screen
      footer={
        <View style={styles.footer}>
          <ErrorBanner error={error} />
          {unavailablePicked.length ? (
            <Text style={styles.warning}>Not available at this store: {unavailablePicked.join(', ')}</Text>
          ) : null}
          <Button title={replaceKey ? 'Update cart' : 'Add to cart'} onPress={submit} loading={busy} />
        </View>
      }
    >
      <StoreBar />
      <Card>
        <SectionTitle>1. Size and ice</SectionTitle>
        <ChipRow options={SIZES} value={size} onChange={setSize} format={titleCase} />
        <ChipRow options={ICE_LEVELS} value={iceLevel} onChange={setIceLevel} format={(v) => `${titleCase(v)} ice`} />
      </Card>

      <Card>
        <SectionTitle>2. Soda (pick one)</SectionTitle>
        <View style={styles.wrap}>
          {ingredients.soda.map((ing) =>
            option(ing, choice.sodaId === ing.id, () => setChoice((c) => ({ ...c, sodaId: ing.id }))),
          )}
        </View>
      </Card>

      <Card>
        <SectionTitle>3. Syrups (up to {MAX_SYRUPS})</SectionTitle>
        {Object.entries(choice.syrups).map(([id, pumps]) => (
          <Row key={id}>
            <Text style={styles.picked}>{byId[id]?.name || 'Syrup'}</Text>
            <Stepper
              label="pumps"
              value={pumps}
              min={1}
              max={6}
              onChange={(n) => setChoice((c) => ({ ...c, syrups: { ...c.syrups, [id]: n } }))}
            />
          </Row>
        ))}
        <View style={styles.wrap}>
          {ingredients.syrup.map((ing) => option(ing, Boolean(choice.syrups[ing.id]), () => toggleSyrup(ing.id)))}
        </View>
      </Card>

      <Card>
        <SectionTitle>4. Cream (optional)</SectionTitle>
        <View style={styles.wrap}>
          <Chip label="No cream" selected={!choice.creamId} onPress={() => setChoice((c) => ({ ...c, creamId: null }))} />
          {ingredients.cream.map((ing) =>
            option(ing, choice.creamId === ing.id, () => setChoice((c) => ({ ...c, creamId: ing.id }))),
          )}
        </View>
        {choice.creamId ? (
          <ChipRow
            options={Object.keys(CREAM_LEVELS)}
            value={choice.creamLevel}
            onChange={(level) => setChoice((c) => ({ ...c, creamLevel: level }))}
            format={titleCase}
          />
        ) : null}
      </Card>

      <Card>
        <SectionTitle>5. Add-ins (optional)</SectionTitle>
        <View style={styles.wrap}>
          {ingredients.add_in.map((ing) => option(ing, choice.addIns.includes(ing.id), () => toggleAddIn(ing.id)))}
        </View>
      </Card>

      <TextField label="Name your drink (optional)" value={name} onChangeText={setName} maxLength={100} />
      {isSignedIn ? (
        <Chip label="Also save to my favorites" selected={saveFavorite} onPress={() => setSaveFavorite((v) => !v)} />
      ) : null}
      <Muted>The price is calculated when you add the drink to your cart.</Muted>
    </Screen>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  picked: { fontWeight: '700', color: colors.text },
  footer: { gap: spacing.sm },
  warning: { color: colors.red, fontWeight: '600' },
});
