// CreateUserAccount. The agreement version is fetched from the server and accepted with a checkbox.
import React, { useEffect, useState } from 'react';

import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { Muted, Title } from '../../components/Card';
import { Chip } from '../../components/Choice';
import { ErrorBanner } from '../../components/Feedback';
import Screen from '../../components/Screen';
import TextField from '../../components/TextField';
import { useAuth } from '../../context/AuthContext';

const FIELDS = { name: 'Name', username: 'Username', email: 'Email', password: 'Password' };

export default function SignUpScreen({ navigation }) {
  const { signUp } = useAuth();
  const [form, setForm] = useState({ name: '', username: '', email: '', password: '' });
  const [agreementVersion, setAgreementVersion] = useState(null);
  const [accepted, setAccepted] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    usersApi
      .getAgreement()
      .then((res) => setAgreementVersion(res.currentVersion))
      .catch(setError);
  }, []);

  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async () => {
    const missing = Object.keys(FIELDS).filter((k) => !form[k].trim());
    if (missing.length) {
      setFieldErrors(Object.fromEntries(missing.map((k) => [k, `${FIELDS[k]} is required.`])));
      return;
    }
    if (!accepted) {
      setError('Please accept the account agreement to continue.');
      return;
    }
    setBusy(true);
    setError(null);
    setFieldErrors({});
    try {
      await signUp({ ...form, username: form.username.trim(), email: form.email.trim(), agreementVersion });
      navigation.replace('Preferences', { firstTime: true });
    } catch (err) {
      // Field-level messages from serializer validation, otherwise one banner.
      const details = err.details || {};
      const mapped = Object.fromEntries(
        Object.entries(details)
          .filter(([k]) => k in FIELDS)
          .map(([k, v]) => [k, Array.isArray(v) ? v.join(' ') : String(v)]),
      );
      setFieldErrors(mapped);
      if (!Object.keys(mapped).length) setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Title>Create account</Title>
      <Muted>Your account works at every CodePop location.</Muted>
      <ErrorBanner error={error} />
      <TextField label="Name" value={form.name} onChangeText={set('name')} error={fieldErrors.name} autoComplete="name" />
      <TextField
        label="Username"
        value={form.username}
        onChangeText={set('username')}
        error={fieldErrors.username}
        autoCapitalize="none"
      />
      <TextField
        label="Email"
        value={form.email}
        onChangeText={set('email')}
        error={fieldErrors.email}
        autoCapitalize="none"
        keyboardType="email-address"
        autoComplete="email"
      />
      <TextField
        label="Password"
        value={form.password}
        onChangeText={set('password')}
        error={fieldErrors.password}
        secureTextEntry
        autoComplete="new-password"
      />
      <Muted>At least 8 characters. Avoid common passwords.</Muted>
      <Chip
        label="I agree to the CodePop account agreement"
        note={agreementVersion ? `Version ${agreementVersion}` : undefined}
        selected={accepted}
        onPress={() => setAccepted((a) => !a)}
      />
      <Muted>
        The agreement covers how CodePop stores your account, orders, and (only if you allow it) location.
        {/* TODO: show the full agreement text once the team writes it. */}
      </Muted>
      <Button title="Create account" onPress={submit} loading={busy} disabled={!agreementVersion} />
      <Button title="Already have an account? Sign in" variant="link" onPress={() => navigation.replace('SignIn')} />
    </Screen>
  );
}
