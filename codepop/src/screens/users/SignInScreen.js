import React, { useState } from 'react';

import Button from '../../components/Button';
import { Title } from '../../components/Card';
import { ErrorBanner } from '../../components/Feedback';
import Screen from '../../components/Screen';
import TextField from '../../components/TextField';
import { useAuth } from '../../context/AuthContext';

export default function SignInScreen({ navigation }) {
  const { signIn } = useAuth();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const submit = async () => {
    if (!identifier.trim() || !password) {
      setError('Enter your username or email and your password.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await signIn(identifier.trim(), password);
      navigation.replace(res.agreementRequired ? 'Agreement' : 'Home');
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Title>Sign in</Title>
      <ErrorBanner error={error} />
      <TextField
        label="Username or email"
        value={identifier}
        onChangeText={setIdentifier}
        autoCapitalize="none"
        autoComplete="username"
        textContentType="username"
      />
      <TextField
        label="Password"
        value={password}
        onChangeText={setPassword}
        secureTextEntry
        autoComplete="password"
        textContentType="password"
        onSubmitEditing={submit}
      />
      <Button title="Sign in" onPress={submit} loading={busy} />
      <Button title="New here? Create an account" variant="link" onPress={() => navigation.replace('SignUp')} />
    </Screen>
  );
}
