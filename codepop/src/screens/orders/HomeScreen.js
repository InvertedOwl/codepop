import React from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';

import Button from '../../components/Button';
import { Card, Muted, Title } from '../../components/Card';
import Screen from '../../components/Screen';
import StoreBar from '../../components/StoreBar';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useAccessibleInterfaces } from '../../hooks/useAccessibleInterfaces';
import { colors, spacing } from '../../theme';

export default function HomeScreen({ navigation }) {
  const { user, isSignedIn } = useAuth();
  const { count } = useCart();
  const { interfaces: staffInterfaces } = useAccessibleInterfaces();

  return (
    <Screen>
      <Title>{isSignedIn ? `Hi, ${user?.name?.split(' ')[0] || 'there'}!` : 'Welcome to CodePop'}</Title>
      <Muted>Build your perfect soda, or let our AI surprise you.</Muted>
      <StoreBar />

      <Card style={styles.hero}>
        <Image
          source={require('../../../assets/robot-with-soda.png')}
          style={styles.image}
          accessibilityLabel="A robot holding a soda"
        />
        <View style={styles.heroButtons}>
          <Button title="Surprise me (AI drink)" onPress={() => navigation.navigate('AiDrink')} />
          <Button title="Build my own" variant="secondary" onPress={() => navigation.navigate('DrinkDesign')} />
          <Button title="Browse the menu" variant="secondary" onPress={() => navigation.navigate('Menu')} />
        </View>
      </Card>

      {count > 0 ? <Button title={`View cart (${count})`} onPress={() => navigation.navigate('Cart')} /> : null}

      {isSignedIn ? (
        <View style={styles.links}>
          <Button title="My favorites" variant="link" onPress={() => navigation.navigate('Favorites')} />
          <Button title="My orders" variant="link" onPress={() => navigation.navigate('MyOrders')} />
          <Button title="Account" variant="link" onPress={() => navigation.navigate('Account')} />
          {staffInterfaces.length > 0 ? (
            <Button title="Staff tools" variant="link" onPress={() => navigation.navigate('StaffHome')} />
          ) : null}
        </View>
      ) : (
        <Card>
          <Text style={styles.cta}>Save favorites and get drinks picked for your taste.</Text>
          <View style={styles.links}>
            <Button title="Sign in" variant="secondary" onPress={() => navigation.navigate('SignIn')} />
            <Button title="Create account" variant="link" onPress={() => navigation.navigate('SignUp')} />
            <Button title="Find a guest order" variant="link" onPress={() => navigation.navigate('MyOrders')} />
          </View>
        </Card>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { alignItems: 'center', backgroundColor: '#FFF4EF', borderColor: colors.peach },
  image: { width: 160, height: 160, resizeMode: 'contain' },
  heroButtons: { alignSelf: 'stretch', gap: spacing.sm },
  links: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  cta: { fontSize: 15, color: colors.text },
});
