// Admin dashboard panel: Accounts (LLD "Admin Dashboard"). Owner: Dev B. Only the owner edits this file.
// Props: covers = { stores, region, allStores } from GetAccessibleInterfaces (or the store a super admin opened),
// or null while it is not loaded. The dashboard draws the card and title.
// Flow: search accounts -> select one -> edit, freeze/unfreeze, or remove it; or create a manager account.
// The server decides what each caller may change; this panel shows its answer (and never another store's data).
import React, { useCallback, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import * as usersApi from '../../../api/users';
import Button from '../../../components/Button';
import { Muted, Row, SectionTitle } from '../../../components/Card';
import { ChipRow } from '../../../components/Choice';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../../components/Feedback';
import { Text } from '../../../components/Text';
import TextField from '../../../components/TextField';
import { colors, radius, spacing } from '../../../theme';
import { titleCase } from '../../../utils/format';

// The roles an admin may give at their store (LLD EditUser / CreateUserAccount). Other changes go to a
// super admin through an appeal.
const ASSIGNABLE_ROLES = ['account_user', 'manager'];

export default function AccountsPanel({ covers }) {
  const store = covers?.stores?.length === 1 ? covers.stores[0] : null;
  const [view, setView] = useState('search'); // 'search' | 'create'
  const [selected, setSelected] = useState(null);

  if (!covers) return <Loading label="Loading your store…" />;
  if (!store) return <Notice>Account tools need exactly one store. Ask a super admin to check your assignment.</Notice>;

  return (
    <View style={styles.panel}>
      <ChipRow
        options={['search', 'create']}
        value={view}
        onChange={(next) => { setView(next); setSelected(null); }}
        format={(v) => (v === 'search' ? 'Find an account' : 'Add a manager')}
      />
      {view === 'create' ? (
        <CreateManager store={store} onCreated={(user) => { setView('search'); setSelected(user); }} />
      ) : selected ? (
        <AccountDetails
          key={selected.id}
          account={selected}
          store={store}
          onBack={() => setSelected(null)}
          onChanged={setSelected}
        />
      ) : (
        <AccountSearch store={store} onSelect={setSelected} />
      )}
    </View>
  );
}

function AccountSearch({ store, onSelect }) {
  const [query, setQuery] = useState('');
  const [state, setState] = useState({ loading: false, result: null, error: null });

  const search = useCallback(async () => {
    setState({ loading: true, result: null, error: null });
    try {
      setState({ loading: false, result: await usersApi.searchUsers(query.trim(), store.id), error: null });
    } catch (error) {
      setState({ loading: false, result: null, error });
    }
  }, [query, store.id]);

  const users = state.result?.users || [];
  return (
    <View style={styles.panel}>
      <TextField
        label={`Search accounts at ${store.name}`}
        value={query}
        onChangeText={setQuery}
        onSubmitEditing={search}
        autoCapitalize="none"
        placeholder="Part of a username, or a full email"
        returnKeyType="search"
      />
      <Button title="Search" onPress={search} loading={state.loading} />
      <ErrorBanner error={state.error} onRetry={search} />
      {state.result && users.length === 0 ? (
        <EmptyState title="No matching accounts" message={`No account at ${store.name} matches "${query.trim()}".`} />
      ) : null}
      {users.map((user) => (
        <Pressable
          key={user.id}
          accessibilityRole="button"
          accessibilityLabel={`${user.username}, ${user.name}, ${titleCase(user.role)}${user.isFrozen ? ', frozen' : ''}`}
          onPress={() => onSelect(user)}
          style={({ pressed }) => [styles.result, pressed && styles.pressed]}
        >
          <Text style={styles.strong}>{user.username}</Text>
          <Muted>
            {user.name} · {titleCase(user.role)}
            {user.isFrozen ? ' · Frozen' : ''}
          </Muted>
        </Pressable>
      ))}
      {state.result?.hasMore ? <Notice>Showing the first 50 accounts. Type more of the name to narrow it.</Notice> : null}
    </View>
  );
}

function AccountDetails({ account, store, onBack, onChanged }) {
  const [mode, setMode] = useState('view'); // 'view' | 'edit' | 'confirmFreeze' | 'confirmRemove'
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(null);

  const run = async (action, after) => {
    setBusy(true);
    setError(null);
    setDone(null);
    try {
      const result = await action();
      after(result);
      setMode('view');
    } catch (err) {
      setError(err); // the form and its inputs stay as they were
    } finally {
      setBusy(false);
    }
  };

  if (done === 'removed') {
    return (
      <View style={styles.panel}>
        <Notice tone="success">{account.username} was removed from {store.name}.</Notice>
        <Button title="Back to search" variant="secondary" onPress={onBack} />
      </View>
    );
  }

  const freezeVerb = account.isFrozen ? 'Unfreeze' : 'Freeze';
  return (
    <View style={styles.panel}>
      <Button title="‹ Back to search" variant="link" onPress={onBack} style={styles.back} />
      <SectionTitle>{account.username}</SectionTitle>
      <Detail label="Name" value={account.name} />
      <Detail label="Email" value={account.email} />
      <Detail label="Role" value={titleCase(account.role)} />
      <Detail label="Home store" value={account.homeStoreName} />
      <Detail label="Status" value={account.isFrozen ? 'Frozen (cannot sign in)' : 'Active'} />
      <ErrorBanner error={error} />
      {done ? <Notice tone="success">{done}</Notice> : null}

      {mode === 'edit' ? (
        <EditAccount
          account={account}
          store={store}
          busy={busy}
          onCancel={() => { setMode('view'); setError(null); }}
          onSave={(changes) =>
            run(
              () => usersApi.editUser(account.id, changes),
              (user) => {
                onChanged({ ...account, ...user, homeStoreId: String(user.homeStoreId) });
                setDone('Changes saved.');
              },
            )
          }
        />
      ) : null}

      {mode === 'confirmFreeze' ? (
        <Confirm
          message={`${freezeVerb} ${account.username} at ${store.name}?${account.isFrozen ? '' : ' They are signed out everywhere and cannot sign in until unfrozen.'}`}
          confirmTitle={freezeVerb}
          busy={busy}
          onCancel={() => setMode('view')}
          onConfirm={() =>
            run(
              () => usersApi.setUserFrozen(account.id, !account.isFrozen),
              () => {
                onChanged({ ...account, isFrozen: !account.isFrozen });
                setDone(account.isFrozen ? 'Account unfrozen.' : 'Account frozen.');
              },
            )
          }
        />
      ) : null}

      {mode === 'confirmRemove' ? (
        <Confirm
          message={`Remove ${account.username} (${account.name}) at ${store.name}? Their personal details are erased and this can't be undone. Past orders are kept.`}
          confirmTitle="Remove account"
          busy={busy}
          onCancel={() => setMode('view')}
          onConfirm={() => run(() => usersApi.deleteUser(account.id), () => setDone('removed'))}
        />
      ) : null}

      {mode === 'view' ? (
        <Row style={styles.actions}>
          <Button title="Edit" variant="secondary" onPress={() => { setDone(null); setMode('edit'); }} />
          <Button title={freezeVerb} variant="secondary" onPress={() => { setDone(null); setMode('confirmFreeze'); }} />
          <Button title="Remove" variant="danger" onPress={() => { setDone(null); setMode('confirmRemove'); }} />
        </Row>
      ) : null}
    </View>
  );
}

function EditAccount({ account, store, busy, onCancel, onSave }) {
  const [form, setForm] = useState({ name: account.name, username: account.username, email: account.email, role: account.role });
  const set = (field) => (value) => setForm((f) => ({ ...f, [field]: value }));
  const roleOptions = ASSIGNABLE_ROLES.includes(account.role) ? ASSIGNABLE_ROLES : null;

  const save = () => {
    const changes = {};
    for (const field of ['name', 'username', 'email']) {
      if (form[field].trim() !== (account[field] || '')) changes[field] = form[field].trim();
    }
    if (form.role !== account.role) {
      changes.role = form.role;
      if (form.role === 'manager') changes.storeIds = [store.id];
    }
    onSave(changes);
  };

  return (
    <View style={styles.form}>
      <TextField label="Name" value={form.name} onChangeText={set('name')} />
      <TextField label="Username" value={form.username} onChangeText={set('username')} autoCapitalize="none" />
      <TextField label="Email" value={form.email} onChangeText={set('email')} autoCapitalize="none" keyboardType="email-address" />
      {roleOptions ? (
        <>
          <Text style={styles.strong}>Role</Text>
          <ChipRow options={roleOptions} value={form.role} onChange={set('role')} format={titleCase} />
        </>
      ) : (
        <Muted>Role: {titleCase(account.role)}. Only a super admin changes this role; ask through an appeal.</Muted>
      )}
      <Row style={styles.actions}>
        <Button title="Save" onPress={save} loading={busy} />
        <Button title="Cancel" variant="secondary" onPress={onCancel} disabled={busy} />
      </Row>
    </View>
  );
}

function CreateManager({ store, onCreated }) {
  const [form, setForm] = useState({ name: '', username: '', email: '', password: '' });
  const [state, setState] = useState({ busy: false, error: null });
  const set = (field) => (value) => setForm((f) => ({ ...f, [field]: value }));
  const ready = form.name.trim() && form.username.trim() && form.email.trim() && form.password;

  const create = async () => {
    setState({ busy: true, error: null });
    try {
      const user = await usersApi.createStaffAccount({
        name: form.name.trim(),
        username: form.username.trim(),
        email: form.email.trim(),
        password: form.password,
        role: 'manager',
        storeIds: [store.id],
      });
      onCreated({
        ...user,
        id: String(user.id),
        homeStoreId: String(user.homeStoreId),
        isFrozen: false,
        storeIds: [store.id],
      });
    } catch (error) {
      setState({ busy: false, error }); // keep what was typed
    }
  };

  return (
    <View style={styles.form}>
      <Muted>The new manager works at {store.name}. Share the temporary password with them privately.</Muted>
      <TextField label="Name" value={form.name} onChangeText={set('name')} />
      <TextField label="Username" value={form.username} onChangeText={set('username')} autoCapitalize="none" />
      <TextField label="Email" value={form.email} onChangeText={set('email')} autoCapitalize="none" keyboardType="email-address" />
      <TextField label="Temporary password" value={form.password} onChangeText={set('password')} secureTextEntry />
      <ErrorBanner error={state.error} />
      <Button title={`Add manager to ${store.name}`} onPress={create} loading={state.busy} disabled={!ready} />
    </View>
  );
}

function Confirm({ message, confirmTitle, busy, onCancel, onConfirm }) {
  return (
    <View style={styles.confirm} accessibilityRole="alert">
      <Text style={styles.strong}>{message}</Text>
      <Row style={styles.actions}>
        <Button title={confirmTitle} variant="danger" onPress={onConfirm} loading={busy} />
        <Button title="Cancel" variant="secondary" onPress={onCancel} disabled={busy} />
      </Row>
    </View>
  );
}

function Detail({ label, value }) {
  return (
    <Text>
      <Text style={styles.strong}>{label}: </Text>
      {value || '—'}
    </Text>
  );
}

const styles = StyleSheet.create({
  panel: { gap: spacing.sm },
  form: { gap: spacing.sm },
  result: {
    padding: spacing.sm,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    gap: 2,
  },
  pressed: { opacity: 0.7 },
  strong: { fontWeight: '700', color: colors.text },
  actions: { flexWrap: 'wrap', gap: spacing.sm },
  back: { alignSelf: 'flex-start' },
  confirm: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surface },
});
