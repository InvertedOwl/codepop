// Requirements "Geolocation and AI": ask for location; on accept, list nearby stores; on deny, list all.
import * as Location from 'expo-location';
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, StyleSheet } from 'react-native';

import * as ordersApi from '../../api/orders';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { ErrorBanner, Loading, Notice } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import { useSelectedStore } from '../../context/StoreContext';
import { colors } from '../../theme';
import { formatTime } from '../../utils/format';

export default function StorePickerScreen({ navigation }) {
  const { store: selected, selectStore } = useSelectedStore();
  const [stores, setStores] = useState(null);
  const [error, setError] = useState(null);
  const [locationNote, setLocationNote] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    let coords = null;
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status === 'granted') {
        const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
        coords = position.coords;
        setLocationNote(null);
      } else {
        setLocationNote('Location is off, so all stores are listed. Turn it on to see the closest ones first.');
      }
    } catch {
      setLocationNote("We couldn't get your location, so all stores are listed.");
    }
    try {
      const res = await ordersApi.getNearbyStores(coords?.latitude, coords?.longitude, coords ? 15 : 50);
      setStores(res.stores);
    } catch (err) {
      setError(err);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const choose = async (store) => {
    await selectStore(store);
    navigation.goBack();
  };

  return (
    <Screen onRefresh={load} refreshing={false}>
      <SectionTitle>Choose a store</SectionTitle>
      {locationNote ? <Notice>{locationNote}</Notice> : null}
      <ErrorBanner error={error} onRetry={load} />
      {!stores && !error ? <Loading label="Finding stores…" /> : null}
      {(stores || []).map((s) => (
        <Pressable
          key={s.id}
          accessibilityRole="button"
          accessibilityLabel={`${s.name}, ${s.isOpenNow ? 'open now' : 'closed now'}${
            s.distanceMiles != null ? `, ${s.distanceMiles} miles away` : ''
          }`}
          onPress={() => choose(s)}
        >
          <Card style={selected?.id === s.id && styles.selected}>
            <Row>
              <Text style={styles.name}>{s.name}</Text>
              {s.distanceMiles != null ? <Muted>{s.distanceMiles} mi</Muted> : null}
            </Row>
            <Muted>{s.address}</Muted>
            <Text style={s.isOpenNow ? styles.open : styles.closed}>
              {s.isOpenNow ? '● Open now' : `○ Closed · opens ${formatTime(s.nextOpeningTime, s.timeZone)}`}
            </Text>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  selected: { borderColor: colors.pink, borderWidth: 2 },
  name: { fontSize: 16, fontWeight: '700', color: colors.text, flexShrink: 1 },
  open: { color: colors.green, fontWeight: '600' },
  closed: { color: colors.muted, fontWeight: '600' },
});
