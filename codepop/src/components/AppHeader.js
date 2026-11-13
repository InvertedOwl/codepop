// Custom app header (LLD "AccountHeader"): the logo on the left (goes Home) and
// "Welcome, <name>" with a profile picture on the right (goes to Account, or Sign In for guests).
import { MaterialCommunityIcons } from '@expo/vector-icons';
import React from 'react';
import { Image, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useAuth } from '../context/AuthContext';
import useProfilePicture from '../hooks/useProfilePicture';
import { goToMain } from '../navigation/navigationRef';
import { colors, fonts, spacing } from '../theme';
import { Text } from './Text';

const AVATAR_SIZE = 52;

export function Logo({ size = 68 }) {
  const textStyle = [styles.logoText, { fontSize: size * 0.3, lineHeight: size * 0.33 }];
  return (
    <View style={[styles.logo, { width: size, height: size, borderRadius: size / 2 }]}>
      <Text style={textStyle}>Code</Text>
      <Text style={textStyle}>Pop</Text>
    </View>
  );
}

// `locked` hides the account link and disables the logo (e.g. while the account agreement is required).
export default function AppHeader({ locked = false }) {
  const insets = useSafeAreaInsets();
  const { user, isSignedIn } = useAuth();
  const picture = useProfilePicture();
  const firstName = user?.name?.trim().split(/\s+/)[0];
  const welcome = isSignedIn ? `Welcome, ${firstName || 'friend'}` : 'Welcome! Sign in';

  return (
    <View style={[styles.bar, { paddingTop: insets.top + spacing.sm }]}>
      <View style={styles.inner}>
        <Pressable
          accessibilityRole="link"
          accessibilityLabel="CodePop home"
          disabled={locked}
          onPress={() => goToMain('Home')}
          hitSlop={8}
        >
          <Logo />
        </Pressable>

        {locked ? null : (
          <Pressable
            accessibilityRole="link"
            accessibilityLabel={isSignedIn ? `${welcome}. Open your account settings` : 'Sign in'}
            onPress={() => goToMain(isSignedIn ? 'Account' : 'SignIn')}
            style={({ pressed }) => [styles.account, pressed && styles.pressed]}
          >
            <Text style={styles.welcome} numberOfLines={1}>
              {welcome}
            </Text>
            <View style={styles.avatar}>
              {picture ? (
                <Image source={picture} style={styles.avatarImage} accessibilityIgnoresInvertColors />
              ) : (
                <MaterialCommunityIcons name="account" size={34} color={colors.pink} />
              )}
            </View>
          </Pressable>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { backgroundColor: colors.background, paddingBottom: spacing.sm },
  inner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    width: '100%',
    maxWidth: 720,
    alignSelf: 'center',
  },
  logo: { backgroundColor: colors.pink, alignItems: 'center', justifyContent: 'center' },
  logoText: { fontFamily: fonts.display, color: colors.onAccent, textAlign: 'center' },
  account: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    flexShrink: 1,
    minHeight: 48,
  },
  pressed: { opacity: 0.7 },
  welcome: { fontSize: 20, fontWeight: '800', color: colors.text, flexShrink: 1 },
  avatar: {
    width: AVATAR_SIZE,
    height: AVATAR_SIZE,
    borderRadius: AVATAR_SIZE / 2,
    backgroundColor: colors.pinkLight,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  avatarImage: { width: '100%', height: '100%' },
});
