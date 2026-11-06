import { NavigationContainer } from '@react-navigation/native';
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Loading } from './src/components/Feedback';
import { AuthProvider, useAuth } from './src/context/AuthContext';
import { CartProvider } from './src/context/CartContext';
import { StoreProvider } from './src/context/StoreContext';
import RootNavigator from './src/navigation/RootNavigator';
import PaymentsProvider from './src/payments/PaymentsProvider';

function AppBody() {
  const { loading } = useAuth();
  if (loading) return <Loading label="Starting CodePop…" />;
  return (
    <NavigationContainer>
      <RootNavigator />
    </NavigationContainer>
  );
}

export default function App() {
  // If the font fails to load the app still runs with the system font.
  const [fontsLoaded, fontError] = useFonts({ CherryBombOne: require('./assets/fonts/CherryBombOne-Regular.ttf') });
  if (!fontsLoaded && !fontError) return null;

  return (
    <SafeAreaProvider>
      <PaymentsProvider>
        <AuthProvider>
          <StoreProvider>
            <CartProvider>
              <StatusBar style="dark" />
              <AppBody />
            </CartProvider>
          </StoreProvider>
        </AuthProvider>
      </PaymentsProvider>
    </SafeAreaProvider>
  );
}
