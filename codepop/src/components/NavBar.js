// Bottom navigation bar (LLD "NavigationBar"): Home, Order (drink), Cart (with item count), Chat,
// then a button for each staff dashboard the signed-in user's role has (navigation/dashboards.js).
// The current destination gets a pink ring and a filled icon, so it isn't shown by color alone.
import { MaterialCommunityIcons } from '@expo/vector-icons';
import React, { useEffect, useState } from 'react';
import { Keyboard, Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { dashboardsFor } from '../navigation/dashboards';
import { goToMain } from '../navigation/navigationRef';
import { colors, spacing } from '../theme';
import { Text } from './Text';

const ITEM_SIZE = 58;

// `routes`: the screens that count as being "in" that destination (LLD: Cart stays selected during checkout).
export const TABS = [
  { key: 'home', route: 'Home', label: 'Home', icon: 'home', routes: ['Home'] },
  { key: 'order', route: 'DrinkDesign', label: 'Order a drink', icon: 'cup', routes: ['DrinkDesign', 'Menu', 'AiDrink'] },
  { key: 'cart', route: 'Cart', label: 'Cart', icon: 'cart', routes: ['Cart', 'Checkout', 'FakeCheckout'] },
  { key: 'chat', route: 'Chat', label: 'Chat', icon: 'chat', routes: ['Chat'] },
];

function dashboardTabs(role) {
  const dashboards = dashboardsFor(role);
  return dashboards.map((d) => ({
    key: `dashboard:${d.key}`,
    route: d.route,
    params: { dashboard: d.key },
    label: d.title,
    icon: d.icon,
    // The placeholder screen opened without a dashboard param shows the role's first dashboard.
    isSelected: (current) =>
      current?.name === d.route && (current.params?.dashboard ?? dashboards[0].key) === d.key,
  }));
}

function isSelected(tab, current) {
  return tab.isSelected ? tab.isSelected(current) : tab.routes.includes(current?.name);
}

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

// `route`: the screen on top, { name, params }.
export default function NavBar({ route }) {
  const insets = useSafeAreaInsets();
  const { count } = useCart();
  const { user, isSignedIn } = useAuth();
  const keyboardOpen = useKeyboardOpen();
  // The bar would sit on top of the keyboard and cover the field being typed in.
  if (keyboardOpen) return null;

  const tabs = isSignedIn ? [...TABS, ...dashboardTabs(user?.role)] : TABS;
  return (
    <View style={[styles.bar, { paddingBottom: Math.max(insets.bottom, spacing.sm) }]}>
      <View style={[styles.inner, tabs.length > 4 && styles.innerCrowded]} accessibilityRole="tablist">
        {tabs.map((tab) => {
          const selected = isSelected(tab, route);
          const isCart = tab.key === 'cart';
          const label = isCart ? `Cart, ${count} ${count === 1 ? 'drink' : 'drinks'}` : tab.label;
          return (
            <Pressable
              key={tab.key}
              accessibilityRole="tab"
              accessibilityLabel={label}
              accessibilityState={{ selected }}
              aria-selected={selected}
              onPress={() => goToMain(tab.route, tab.params)}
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
  // With a dashboard button, space the five evenly so they still fit a 320px-wide phone.
  innerCrowded: { gap: 0, justifyContent: 'space-evenly', width: '100%', maxWidth: 400, alignSelf: 'center' },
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
