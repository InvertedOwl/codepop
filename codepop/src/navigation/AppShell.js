// The frame around every screen: custom header on top, the screen stack, navigation bar on the bottom.
// The header and bar live outside the stack so they stay put while screens change.
import { DefaultTheme, NavigationContainer } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import AppHeader from '../components/AppHeader';
import NavBar from '../components/NavBar';
import { colors, fonts } from '../theme';
import { currentRouteName, navigationRef } from './navigationRef';
import RootNavigator from './RootNavigator';

// Screens where the customer must finish something first, so the header links and nav bar are hidden.
const GATED_ROUTES = ['Agreement'];

const navTheme = {
  ...DefaultTheme,
  colors: {
    ...DefaultTheme.colors,
    primary: colors.pink,
    background: colors.background,
    card: colors.background,
    text: colors.text,
    border: colors.border,
    notification: colors.pink,
  },
  fonts: {
    regular: { fontFamily: fonts.regular, fontWeight: 'normal' },
    medium: { fontFamily: fonts.medium, fontWeight: 'normal' },
    bold: { fontFamily: fonts.bold, fontWeight: 'normal' },
    heavy: { fontFamily: fonts.bold, fontWeight: 'normal' },
  },
};

export default function AppShell() {
  const [routeName, setRouteName] = useState(null);
  const sync = useCallback(() => setRouteName(currentRouteName()), []);
  const gated = GATED_ROUTES.includes(routeName);

  return (
    <NavigationContainer ref={navigationRef} theme={navTheme} onReady={sync} onStateChange={sync}>
      <View style={styles.shell}>
        <AppHeader locked={gated} />
        <View style={styles.body}>
          <RootNavigator />
        </View>
        {gated ? null : <NavBar routeName={routeName} />}
      </View>
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  shell: { flex: 1, backgroundColor: colors.background },
  body: { flex: 1 },
});
