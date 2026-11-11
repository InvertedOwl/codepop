import React, { useState } from 'react';

import Button from '../../components/Button';
import { Card, Muted, Row, Title } from '../../components/Card';
import { Chip } from '../../components/Choice';
import { ErrorBanner } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { useAuth } from '../../context/AuthContext';
import { useSelectedStore } from '../../context/StoreContext';
import * as usersApi from '../../api/users';
import { titleCase } from '../../utils/format';

export default function AccountScreen({ navigation }) {
  const { user, signOut, refreshUser } = useAuth();
  const { store } = useSelectedStore();
  const [error, setError] = useState(null);

  const change = async (changes) => {
    setError(null);
    try {
      await usersApi.updateMe(changes);
      await refreshUser();
    } catch (err) {
      setError(err);
    }
  };

  if (!user) return null;
  return (
    <Screen>
      <Title>{user.name}</Title>
      <Muted>
        @{user.username} · {titleCase(user.role)}
      </Muted>
      <ErrorBanner error={error} />
      <Card>
        <Row>
          <Muted>Email</Muted>
          <Muted>{user.email}</Muted>
        </Row>
        <Row>
          <Muted>Preferred store</Muted>
          <Muted>{user.homeStoreName}</Muted>
        </Row>
        {store && store.id !== user.homeStoreId ? (
          <Button
            title={`Make ${store.name} my preferred store`}
            variant="link"
            onPress={() => change({ homeStoreId: store.id })}
          />
        ) : null}
        <Chip
          label="Use my location to suggest stores"
          selected={user.locationOptIn}
          onPress={() => change({ locationOptIn: !user.locationOptIn })}
        />
        <Chip
          label="Send me order notifications"
          selected={user.notificationsOptIn}
          onPress={() => change({ notificationsOptIn: !user.notificationsOptIn })}
        />
      </Card>
      <Button title="Flavor preferences" variant="secondary" onPress={() => navigation.navigate('Preferences')} />
      <Button title="Favorites" variant="secondary" onPress={() => navigation.navigate('Favorites')} />
      <Button title="Order history" variant="secondary" onPress={() => navigation.navigate('MyOrders')} />
      <Button
        title="Sign out"
        variant="link"
        onPress={async () => {
          await signOut();
          navigation.navigate('Home');
        }}
      />
    </Screen>
  );
}
