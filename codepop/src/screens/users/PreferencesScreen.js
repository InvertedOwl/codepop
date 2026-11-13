// Likes and dislikes. The AI never suggests a disliked ingredient and leans toward liked ones.
import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as catalogApi from '../../api/catalog';
import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { Card, Muted, SectionTitle, Title } from '../../components/Card';
import { Chip } from '../../components/Choice';
import { ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import { colors, spacing } from '../../theme';

const NEXT = { undefined: 'like', like: 'dislike', dislike: undefined };
const LABEL = { like: 'like', dislike: 'dislike' };
const SECTIONS = [
  ['soda', 'Sodas'],
  ['syrup', 'Syrups'],
  ['cream', 'Creams'],
  ['add_in', 'Add-ins'],
];

export default function PreferencesScreen({ navigation, route }) {
  const firstTime = route.params?.firstTime;
  const [ingredients, setIngredients] = useState(null);
  const [prefs, setPrefs] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    Promise.all([catalogApi.getIngredients(), usersApi.getPreferences()])
      .then(([ing, p]) => {
        setIngredients(ing.ingredients);
        setPrefs(Object.fromEntries(p.preferences.map((x) => [x.ingredientId, x.preferenceType])));
      })
      .catch(setError);
  }, []);

  const cycle = (id) => {
    setSaved(false);
    setPrefs((p) => {
      const next = NEXT[p[id]];
      const copy = { ...p };
      if (next) copy[id] = next;
      else delete copy[id];
      return copy;
    });
  };

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await usersApi.setPreferences(
        Object.entries(prefs).map(([ingredientId, preferenceType]) => ({ ingredientId, preferenceType })),
      );
      setSaved(true);
      if (firstTime) navigation.replace('Home');
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen footer={<Button title={firstTime ? 'Save and start ordering' : 'Save preferences'} onPress={save} loading={busy} />}>
      <Title>{firstTime ? 'What do you like?' : 'Flavor preferences'}</Title>
      <Muted>Tap once for 👍 like, twice for 👎 dislike, three times to clear.</Muted>
      {saved ? <Notice tone="success">Preferences saved.</Notice> : null}
      <ErrorBanner error={error} />
      {!ingredients && !error ? <Loading /> : null}
      {ingredients
        ? SECTIONS.map(([key, title]) => (
            <Card key={key}>
              <SectionTitle>{title}</SectionTitle>
              <View style={styles.wrap}>
                {ingredients[key].map((ing) => (
                  <Chip
                    key={ing.id}
                    label={`${prefs[ing.id] === 'like' ? '👍 ' : prefs[ing.id] === 'dislike' ? '👎 ' : ''}${ing.name}`}
                    selected={Boolean(prefs[ing.id])}
                    note={prefs[ing.id] ? LABEL[prefs[ing.id]] : undefined}
                    onPress={() => cycle(ing.id)}
                  />
                ))}
              </View>
            </Card>
          ))
        : null}
      {firstTime ? (
        <Text style={styles.skip} onPress={() => navigation.replace('Home')}>
          Skip for now
        </Text>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  skip: { color: colors.pink, textDecorationLine: 'underline', textAlign: 'center' },
});
