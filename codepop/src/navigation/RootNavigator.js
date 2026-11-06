// Every screen and its title. Add new screens here (one line each).
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import AccountScreen from '../screens/AccountScreen';
import AgreementScreen from '../screens/AgreementScreen';
import AiDrinkScreen from '../screens/AiDrinkScreen';
import CartScreen from '../screens/CartScreen';
import CheckoutScreen from '../screens/CheckoutScreen';
import DrinkDesignScreen from '../screens/DrinkDesignScreen';
import FakeCheckoutScreen from '../screens/FakeCheckoutScreen';
import FavoritesScreen from '../screens/FavoritesScreen';
import HomeScreen from '../screens/HomeScreen';
import MenuScreen from '../screens/MenuScreen';
import MyOrdersScreen from '../screens/MyOrdersScreen';
import OrderDetailScreen from '../screens/OrderDetailScreen';
import PreferencesScreen from '../screens/PreferencesScreen';
import SignInScreen from '../screens/SignInScreen';
import SignUpScreen from '../screens/SignUpScreen';
import StaffHomeScreen from '../screens/StaffHomeScreen';
import StorePickerScreen from '../screens/StorePickerScreen';
import { colors, fonts } from '../theme';

const Stack = createNativeStackNavigator();

function HeaderActions({ navigation }) {
  const { count } = useCart();
  const { isSignedIn } = useAuth();
  return (
    <View style={styles.actions}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Cart, ${count} drinks`}
        onPress={() => navigation.navigate('Cart')}
        style={styles.action}
      >
        <Text style={styles.actionText}>🛒 {count}</Text>
      </Pressable>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={isSignedIn ? 'Account' : 'Sign in'}
        onPress={() => navigation.navigate(isSignedIn ? 'Account' : 'SignIn')}
        style={styles.action}
      >
        <Text style={styles.actionText}>{isSignedIn ? '👤' : 'Sign in'}</Text>
      </Pressable>
    </View>
  );
}

const SCREENS = [
  ['Home', HomeScreen, 'CodePop'],
  ['StorePicker', StorePickerScreen, 'Choose a store'],
  ['Menu', MenuScreen, 'Menu'],
  ['AiDrink', AiDrinkScreen, 'AI drink'],
  ['DrinkDesign', DrinkDesignScreen, 'Build a drink'],
  ['Cart', CartScreen, 'Cart'],
  ['Checkout', CheckoutScreen, 'Checkout'],
  ['FakeCheckout', FakeCheckoutScreen, 'Test checkout'],
  ['OrderDetail', OrderDetailScreen, 'Your order'],
  ['MyOrders', MyOrdersScreen, 'Orders'],
  ['SignIn', SignInScreen, 'Sign in'],
  ['SignUp', SignUpScreen, 'Create account'],
  ['Agreement', AgreementScreen, 'Account agreement'],
  ['Account', AccountScreen, 'Account'],
  ['Preferences', PreferencesScreen, 'Preferences'],
  ['Favorites', FavoritesScreen, 'Favorites'],
  ['StaffHome', StaffHomeScreen, 'Staff tools'],
];

export default function RootNavigator() {
  const { agreementRequired } = useAuth();
  return (
    <Stack.Navigator
      initialRouteName={agreementRequired ? 'Agreement' : 'Home'}
      screenOptions={({ navigation }) => ({
        headerStyle: { backgroundColor: colors.lavender },
        headerTintColor: colors.text,
        headerTitleStyle: { fontFamily: fonts.display },
        headerRight: () => <HeaderActions navigation={navigation} />,
      })}
    >
      {SCREENS.map(([name, component, title]) => (
        <Stack.Screen key={name} name={name} component={component} options={{ title }} />
      ))}
    </Stack.Navigator>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: 'row', gap: 4 },
  action: { minWidth: 44, minHeight: 44, paddingHorizontal: 8, alignItems: 'center', justifyContent: 'center' },
  actionText: { fontSize: 16, fontWeight: '700', color: colors.text },
});
