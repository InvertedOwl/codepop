// Bottom navigation bar (LLD "NavigationBar"): Home, Order (drink), Cart (with item count), Chat.
// The current destination gets a pink ring and a filled icon, so it isn't shown by color alone.
import { MaterialCommunityIcons } from '@expo/vector-icons';
import React, { useEffect, useState } from 'react';
import { Keyboard, Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useCart } from '../context/CartContext';
import { goToMain } from '../navigation/navigationRef';
import { colors, spacing } from '../theme';
import { Text } from './Text';

const ITEM_SIZE = 58;

// `routes`: the screens that count as being "in" that destination (LLD: Cart stays selected during checkout).
export const TABS = [
  { route: 'Home', label: 'Home', icon: 'home', routes: ['Home'] },
  { route: 'DrinkDesign', label: 'Order a drink', icon: 'cup', routes: ['DrinkDesign', 'Menu', 'AiDrink'] },
  { route: 'Cart', label: 'Cart', icon: 'cart', routes: ['Cart', 'Checkout', 'FakeCheckout'] },
  { route: 'Chat', label: 'Chat', icon: 'chat', routes: ['Chat'] },
];

function useKeyboardOpen() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (Platform.OS === 'web') return undefined;
    const show = Keyboard.addListener('keyboardDidShow', () => setOpen(true));
    const hide = Keyboard.addListener('keyboardDidHide', () => setOpen(false));
    return () => {
      show.remove();
      hide.remove();
    };
  }, []);
  return open;
}

export default function NavBar({ routeName }) {
  const insets = useSafeAreaInsets();
  const { count } = useCart();
  const keyboardOpen = useKeyboardOpen();
  // The bar would sit on top of the keyboard and cover the field being typed in.
  if (keyboardOpen) return null;

  return (
    <View style={[styles.bar, { paddingBottom: Math.max(insets.bottom, spacing.sm) }]}>
      <View style={styles.inner} accessibilityRole="tablist">
        {TABS.map((tab) => {
          const selected = tab.routes.includes(routeName);
          const isCart = tab.route === 'Cart';
          const label = isCart ? `Cart, ${count} ${count === 1 ? 'drink' : 'drinks'}` : tab.label;
          return (
            <Pressable
              key={tab.route}
              accessibilityRole="tab"
              accessibilityLabel={label}
              accessibilityState={{ selected }}
              aria-selected={selected}
              onPress={() => goToMain(tab.route)}
              // The pressable itself is the circle, so focus and tap highlights are round too.
              style={({ pressed }) => [styles.item, selected && styles.itemSelected, pressed && styles.pressed]}
            >
              <MaterialCommunityIcons
                name={selected ? tab.icon : `${tab.icon}-outline`}
                size={28}
                color={selected ? colors.pink : colors.text}
              />
              {isCart && count > 0 ? (
                <View style={styles.badge}>
                  <Text style={styles.badgeText}>{count > 99 ? '99+' : count}</Text>
                </View>
              ) : null}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    backgroundColor: colors.background,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingTop: spacing.sm,
  },
  inner: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    gap: spacing.md,
  },
  item: {
    width: ITEM_SIZE,
    height: ITEM_SIZE,
    borderRadius: ITEM_SIZE / 2,
    borderWidth: 3,
    borderColor: 'transparent',
    alignItems: 'center',
    justifyContent: 'center',
  },
  itemSelected: { borderColor: colors.pink },
  pressed: { opacity: 0.6 },
  badge: {
    position: 'absolute',
    top: -4,
    right: -6,
    minWidth: 22,
    height: 22,
    borderRadius: 11,
    paddingHorizontal: 5,
    backgroundColor: colors.pink,
    borderWidth: 2,
    borderColor: colors.background,
    alignItems: 'center',
    justifyContent: 'center',
  },
  badgeText: { color: colors.onAccent, fontSize: 12, fontWeight: '700', lineHeight: 14 },
});
