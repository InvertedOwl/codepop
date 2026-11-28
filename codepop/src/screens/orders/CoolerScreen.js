// VerifyPickupCode: the screen on a store's pickup cooler. The customer types their pickup code, or a QR reader
// "types" the scanned QR code and presses Enter. The device was set up by a manager from the Orders and coolers
// panel; its token lives only on this device (DEVICE_KEY) and no one is signed in here.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import * as ordersApi from '../../api/orders';
import Button from '../../components/Button';
import { Card, Muted, Row, Title } from '../../components/Card';
import { EmptyState, ErrorBanner, Loading } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { Text } from '../../components/Text';
import TextField from '../../components/TextField';
import { colors, fonts, spacing } from '../../theme';
import { loadJSON, saveJSON } from '../../utils/storage';

export const DEVICE_KEY = 'codepop.pickupDevice'; // { deviceToken, storeId, storeName, expiresAt }
const RESET_MS = 20000; // back to the code field after showing which cooler to open

export default function CoolerScreen({ navigation }) {
  const [device, setDevice] = useState(undefined); // undefined while loading, null when not set up
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [opened, setOpened] = useState(null);
  const resetTimer = useRef(null);

  useEffect(() => {
    loadJSON(DEVICE_KEY, null).then(setDevice);
    return () => clearTimeout(resetTimer.current);
  }, []);

  const reset = useCallback(() => {
    clearTimeout(resetTimer.current);
    setOpened(null);
    setCode('');
    setError(null);
  }, []);

  const submit = async () => {
    if (!code.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await ordersApi.verifyPickupCode(device.storeId, code.trim(), device.deviceToken);
      setOpened(result);
      setCode('');
      resetTimer.current = setTimeout(reset, RESET_MS);
    } catch (err) {
      setError(err);
      setCode('');
    } finally {
      setBusy(false);
    }
  };

  const forget = async () => {
    await saveJSON(DEVICE_KEY, null);
    reset();
    setDevice(null);
  };

  if (device === undefined) {
    return (
      <Screen>
        <Loading label="Starting the cooler…" />
      </Screen>
    );
  }
  if (!device) {
    return (
      <Screen>
        <EmptyState
          title="This device isn't set up as a cooler"
          message="A store manager sets it up from the Orders and coolers panel on their dashboard, on this device."
          action={<Button title="Go to home" variant="secondary" onPress={() => navigation.navigate('Home')} />}
        />
      </Screen>
    );
  }

  const deviceRefused = error?.code === 'pickup_device_invalid';
  return (
    <Screen>
      <Title>Pick up your order</Title>
      <Muted>{device.storeName}</Muted>

      {opened ? (
        <Card style={styles.opened}>
          <Text style={styles.big} accessibilityRole="header">
            Open cooler {opened.coolerNumber}
          </Text>
          {opened.items.map((item) => (
            <Row key={item.drink?.id}>
              <Text>
                {item.quantity} × {item.drink?.name}
              </Text>
            </Row>
          ))}
          <Muted>Enjoy your drinks! Please close the cooler door when you’re done.</Muted>
          <Button title="Done" onPress={reset} />
        </Card>
      ) : (
        <View style={styles.form}>
          <ErrorBanner error={error} />
          <TextField
            label="Pickup code"
            value={code}
            onChangeText={setCode}
            onSubmitEditing={submit}
            autoCapitalize="none" // scanned QR data is case-sensitive; the server upper-cases typed codes
            autoCorrect={false}
            autoFocus
            returnKeyType="go"
            placeholder="e.g. K7Q2ZP"
            accessibilityHint="Type the code from your order, or scan its QR code"
          />
          <Button title="Open my cooler" onPress={submit} loading={busy} disabled={!code.trim()} />
          <Muted>You can also scan the QR code on your order screen.</Muted>
        </View>
      )}

      {/* Only offered once the server refuses the device, so customers can't undo the setup. */}
      {deviceRefused ? <Button title="Remove this cooler setup" variant="secondary" onPress={forget} /> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.sm },
  opened: { gap: spacing.sm, alignItems: 'stretch', borderColor: colors.mint, backgroundColor: '#EAFBF5' },
  big: { fontFamily: fonts.display, fontSize: 36, color: colors.text, textAlign: 'center' },
});
