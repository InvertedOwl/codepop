// Rate the drinks in an order (LLD "Rating", RateDrink). Owner: Dev B.
// Opened from Order Details with { orderId }. One 1-5 star control and an optional comment per drink.
// Rating a drink again replaces the earlier rating (one rating per user and drink, checked by the server).
// Asking for help is a separate action: a rating never requests a refund or remake.
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import * as ordersApi from '../../api/orders';
import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { Card, Muted, SectionTitle, Title } from '../../components/Card';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import TextField from '../../components/TextField';
import { useAuth } from '../../context/AuthContext';
import { colors, radius, spacing } from '../../theme';

const STARS = [1, 2, 3, 4, 5];
const COMMENT_MAX = 1000;

export default function RateOrderScreen({ route, navigation }) {
  const orderId = route.params?.orderId;
  const { isSignedIn } = useAuth();
  const [state, setState] = useState({ loading: true, order: null, error: null });

  const load = useCallback(async () => {
    setState({ loading: true, order: null, error: null });
    try {
      setState({ loading: false, order: await ordersApi.getOrderInfo(orderId), error: null });
    } catch (error) {
      setState({ loading: false, order: null, error });
    }
  }, [orderId]);

  useEffect(() => {
    if (isSignedIn && orderId) load();
  }, [isSignedIn, orderId, load]);

  if (!isSignedIn) {
    return (
      <Screen>
        <EmptyState
          title="Sign in to rate drinks"
          message="Ratings are saved to your account."
          action={<Button title="Sign in" onPress={() => navigation.navigate('SignIn')} />}
        />
      </Screen>
    );
  }
  if (!orderId) {
    return (
      <Screen>
        <EmptyState title="No order selected" message="Open an order from your order history to rate it." />
      </Screen>
    );
  }
  if (state.loading) return <Loading label="Loading your order…" />;

  const drinks = uniqueDrinks(state.order);
  return (
    <Screen>
      <Title>Rate your drinks</Title>
      <ErrorBanner error={state.error} onRetry={load} />
      {state.order ? <Muted>Order from {state.order.storeName}</Muted> : null}
      {state.order && drinks.length === 0 ? (
        <EmptyState title="Nothing to rate" message="This order has no drinks that can be rated." />
      ) : null}
      {drinks.map((drink) => (
        <DrinkRating key={drink.id} drink={drink} orderId={orderId} />
      ))}
      {state.order ? (
        <Card>
          <SectionTitle>Something wrong with your order?</SectionTitle>
          <Muted>A rating doesn't ask for a refund or remake. Chat with support for that.</Muted>
          <Button title="Get help with this order" variant="secondary" onPress={() => navigation.navigate('Chat', { orderId })} />
        </Card>
      ) : null}
    </Screen>
  );
}

// Each drink once, even when the order has several of it.
function uniqueDrinks(order) {
  const seen = new Map();
  for (const item of order?.items || []) {
    if (item.drink && !seen.has(item.drink.id)) seen.set(item.drink.id, item.drink);
  }
  return [...seen.values()];
}

function DrinkRating({ drink, orderId }) {
  const [stars, setStars] = useState(0);
  const [comment, setComment] = useState('');
  const [status, setStatus] = useState({ saving: false, saved: null, error: null });

  const submit = async () => {
    setStatus({ saving: true, saved: null, error: null });
    try {
      const res = await usersApi.rateDrink(drink.id, orderId, stars, comment.trim() || null);
      setStatus({ saving: false, saved: res, error: null });
    } catch (error) {
      setStatus({ saving: false, saved: null, error }); // the stars and comment stay, so retrying is one tap
    }
  };

  return (
    <Card>
      <SectionTitle>{drink.name}</SectionTitle>
      <StarPicker value={stars} onChange={(value) => { setStars(value); setStatus((s) => ({ ...s, saved: null })); }} label={drink.name} />
      <TextField
        label="Comment (optional)"
        value={comment}
        onChangeText={(text) => setComment(text.slice(0, COMMENT_MAX))}
        multiline
        placeholder="What did you like, or what could be better?"
      />
      <ErrorBanner error={status.error} onRetry={submit} />
      {status.saved ? (
        <Notice tone="success">
          Thanks! Your {stars}-star rating is saved.
          {status.saved.ticketId ? ' A manager will look at your comment.' : ''}
        </Notice>
      ) : null}
      <Button
        title={status.saved ? 'Update rating' : 'Submit rating'}
        onPress={submit}
        loading={status.saving}
        disabled={stars === 0}
        accessibilityHint={stars === 0 ? 'Choose 1 to 5 stars first.' : undefined}
      />
    </Card>
  );
}

// Five star buttons. The choice is spoken ("3 of 5 stars, selected") and drawn as filled vs. outlined
// stars plus a text label, not by color alone.
function StarPicker({ value, onChange, label }) {
  return (
    <View>
      <View style={styles.stars} accessibilityRole="radiogroup" accessibilityLabel={`Rating for ${label}`}>
        {STARS.map((n) => {
          const selected = value === n;
          return (
            <Pressable
              key={n}
              accessibilityRole="radio"
              accessibilityLabel={`${n} of 5 stars`}
              accessibilityState={{ selected, checked: selected }}
              onPress={() => onChange(n)}
              style={({ pressed }) => [styles.star, selected && styles.starSelected, pressed && styles.pressed]}
            >
              <Text style={styles.starText}>{n <= value ? '★' : '☆'}</Text>
            </Pressable>
          );
        })}
      </View>
      <Muted>{value ? `${value} of 5 stars` : 'No stars chosen yet'}</Muted>
    </View>
  );
}

const styles = StyleSheet.create({
  stars: { flexDirection: 'row', gap: spacing.xs },
  star: {
    minWidth: 48,
    minHeight: 48,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.sm,
    borderWidth: 1.5,
    borderColor: 'transparent',
  },
  starSelected: { borderColor: colors.pink },
  starText: { fontSize: 30, color: colors.pink },
  pressed: { opacity: 0.7 },
});
