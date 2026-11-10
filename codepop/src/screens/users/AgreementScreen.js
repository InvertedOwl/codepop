// Shown when AuthenticateUser returns agreementRequired (a newer agreement version exists).
import React, { useEffect, useState } from 'react';

import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { Card, Muted, Title } from '../../components/Card';
import { ErrorBanner } from '../../components/Feedback';
import Screen from '../../components/Screen';
import { useAuth } from '../../context/AuthContext';

export default function AgreementScreen({ navigation }) {
  const { acceptAgreement, signOut } = useAuth();
  const [version, setVersion] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    usersApi
      .getAgreement()
      .then((res) => setVersion(res.currentVersion))
      .catch(setError);
  }, []);

  const accept = async () => {
    setBusy(true);
    try {
      await acceptAgreement(version);
      navigation.replace('Home');
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Title>Updated agreement</Title>
      <ErrorBanner error={error} />
      <Card>
        <Muted>Version {version || '…'}</Muted>
        <Muted>
          We updated the CodePop account agreement. Please review and accept it to keep using your account.
        </Muted>
      </Card>
      <Button title="Accept and continue" onPress={accept} loading={busy} disabled={!version} />
      <Button title="Sign out instead" variant="link" onPress={async () => { await signOut(); navigation.replace('Home'); }} />
    </Screen>
  );
}
