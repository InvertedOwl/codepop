// The app's screen stack. Screens are registered in each module's routes.js.
// The header and bottom navigation bar are drawn by AppShell, so the stack's own header is hidden;
// the title is still used for the browser tab and screen readers.
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React from 'react';

import { useAuth } from '../context/AuthContext';
import { screens as aiScreens } from '../screens/ai/routes';
import { screens as catalogScreens } from '../screens/catalog/routes';
import { screens as maintenanceScreens } from '../screens/maintenance/routes';
import { screens as orderScreens } from '../screens/orders/routes';
import { screens as userScreens } from '../screens/users/routes';
import { colors } from '../theme';

const Stack = createNativeStackNavigator();

// Each module lists its own screens in src/screens/<module>/routes.js.
const SCREENS = [...orderScreens, ...catalogScreens, ...aiScreens, ...userScreens, ...maintenanceScreens];

const duplicate = SCREENS.map((s) => s.name).find((name, i, names) => names.indexOf(name) !== i);
if (duplicate) throw new Error(`Two screens are registered as "${duplicate}". Route names must be unique.`);

export default function RootNavigator() {
  const { agreementRequired } = useAuth();
  return (
    <Stack.Navigator
      initialRouteName={agreementRequired ? 'Agreement' : 'Home'}
      screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }}
    >
      {SCREENS.map(({ name, component, title }) => (
        <Stack.Screen key={name} name={name} component={component} options={{ title }} />
      ))}
    </Stack.Navigator>
  );
}
