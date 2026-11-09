// The app's navigation stack and shared header. Screens are registered in each module's routes.js.
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { screens as aiScreens } from '../screens/ai/routes';
import { screens as catalogScreens } from '../screens/catalog/routes';
import { screens as maintenanceScreens } from '../screens/maintenance/routes';
import { screens as orderScreens } from '../screens/orders/routes';
import { screens as userScreens } from '../screens/users/routes';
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

// Each module lists its own screens in src/screens/<module>/routes.js.
const SCREENS = [...orderScreens, ...catalogScreens, ...aiScreens, ...userScreens, ...maintenanceScreens];

const duplicate = SCREENS.map((s) => s.name).find((name, i, names) => names.indexOf(name) !== i);
if (duplicate) throw new Error(`Two screens are registered as "${duplicate}". Route names must be unique.`);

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
      {SCREENS.map(({ name, component, title }) => (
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
