// Every screen and its title. Add new screens here (one line each).
// The header and bottom navigation bar are drawn by AppShell, so the stack's own header is hidden;
// the title is still used for the browser tab and screen readers.
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React from 'react';

import { useAuth } from '../context/AuthContext';
import AccountScreen from '../screens/AccountScreen';
import AgreementScreen from '../screens/AgreementScreen';
import AiDrinkScreen from '../screens/AiDrinkScreen';
import CartScreen from '../screens/CartScreen';
import ChatScreen from '../screens/ChatScreen';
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
import { colors } from '../theme';

const Stack = createNativeStackNavigator();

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
  ['Chat', ChatScreen, 'Chat'],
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
      screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }}
    >
      {SCREENS.map(([name, component, title]) => (
        <Stack.Screen key={name} name={name} component={component} options={{ title }} />
      ))}
    </Stack.Navigator>
  );
}
