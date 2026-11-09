import {
  Karla_300Light,
  Karla_400Regular,
  Karla_500Medium,
  Karla_600SemiBold,
  Karla_700Bold,
  Karla_800ExtraBold,
} from '@expo-google-fonts/karla';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Loading } from './src/components/Feedback';
import { AuthProvider, useAuth } from './src/context/AuthContext';
import { CartProvider } from './src/context/CartContext';
import { StoreProvider } from './src/context/StoreContext';
import AppShell from './src/navigation/AppShell';
import PaymentsProvider from './src/payments/PaymentsProvider';

function AppBody() {
  const { loading } = useAuth();
  if (loading) return <Loading label="Starting CodePop…" />;
  return <AppShell />;
}

export default function App() {
  // If the fonts fail to load the app still runs with the system font.
  const [fontsLoaded, fontError] = useFonts({
    Karla_300Light,
    Karla_400Regular,
    Karla_500Medium,
    Karla_600SemiBold,
    Karla_700Bold,
    Karla_800ExtraBold,
    ...MaterialCommunityIcons.font,
  });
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
