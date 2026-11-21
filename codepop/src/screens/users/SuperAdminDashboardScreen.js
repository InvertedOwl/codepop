// Super Admin Dashboard (LLD "Super Admin Dashboard"). Owner: Dev B.
// A searchable nationwide store list (stores that are off are shown, not hidden). Selecting a store opens its
// admin view; the search stays as it was on return. Separate entry points register stores and hubs and revoke
// a store's or hub's key, naming the store or hub before anything is confirmed.
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import * as usersApi from '../../api/users';
import Button from '../../components/Button';
import { Card, Muted, Row, SectionTitle } from '../../components/Card';
import { Chip, ChipRow } from '../../components/Choice';
import { StaffPage } from '../../components/Dashboard';
import { EmptyState, ErrorBanner, Loading, Notice } from '../../components/Feedback';
import { Text } from '../../components/Text';
import TextField from '../../components/TextField';
import { colors, radius, spacing } from '../../theme';

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']; // dayOfWeek 0-6

export default function SuperAdminDashboardScreen({ navigation }) {
  return (
    <StaffPage interfaceKey="super_admin_dashboard" title="Super admin dashboard" navigation={navigation}>
      <SuperAdminTools navigation={navigation} />
    </StaffPage>
  );
}

function SuperAdminTools({ navigation }) {
  const [tool, setTool] = useState('stores'); // 'stores' | 'registerStore' | 'registerHub'
  const [regions, setRegions] = useState([]); // every region seen in the unfiltered directory

  return (
    <View style={styles.stack}>
      <ChipRow
        options={['stores', 'registerStore', 'registerHub']}
        value={tool}
        onChange={setTool}
        format={(v) => ({ stores: 'Stores and hubs', registerStore: 'Register a store', registerHub: 'Register a hub' })[v]}
      />
      {/* The directory stays mounted, so its search and filters are kept while another tool is open. */}
      <View style={tool === 'stores' ? styles.stack : styles.hidden}>
        <Directory navigation={navigation} onRegions={setRegions} />
      </View>
      {tool === 'registerStore' ? <RegisterForm kind="store" regions={regions} /> : null}
      {tool === 'registerHub' ? <RegisterForm kind="hub" regions={regions} /> : null}
    </View>
  );
}

function Directory({ navigation, onRegions }) {
  const [query, setQuery] = useState('');
  const [regionId, setRegionId] = useState(null);
  const [regions, setRegions] = useState([]);
  const [state, setState] = useState({ loading: true, data: null, error: null });
  const [selected, setSelected] = useState(null); // { kind, place }

  const load = useCallback(
    async (q = query, region = regionId) => {
      setState((s) => ({ ...s, loading: true, error: null }));
      try {
        const data = await usersApi.getStoreDirectory(q.trim(), region);
        setState({ loading: false, data, error: null });
        if (!q.trim() && !region) {
          const seen = new Map();
          for (const place of [...data.stores, ...data.hubs]) seen.set(place.region.id, place.region);
          const all = [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
          setRegions(all);
          onRegions(all);
        }
      } catch (error) {
        setState({ loading: false, data: null, error }); // never show the old results as if they matched
      }
    },
    [query, regionId, onRegions],
  );

  useEffect(() => {
    load('', null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const pickRegion = (id) => {
    const next = regionId === id ? null : id;
    setRegionId(next);
    load(query, next);
  };

  const stores = state.data?.stores || [];
  const hubs = state.data?.hubs || [];
  return (
    <View style={styles.stack}>
      <Card>
        <TextField
          label="Search stores and hubs"
          value={query}
          onChangeText={setQuery}
          onSubmitEditing={() => load()}
          placeholder="Name or address"
          returnKeyType="search"
        />
        {regions.length ? (
          <View style={styles.chips}>
            {regions.map((r) => (
              <Chip key={r.id} label={`Region ${r.name}`} selected={regionId === r.id} onPress={() => pickRegion(r.id)} />
            ))}
          </View>
        ) : null}
        <Button title="Search" onPress={() => load()} loading={state.loading} />
      </Card>

      {selected ? (
        <PlaceActions
          key={`${selected.kind}-${selected.place.id}`}
          kind={selected.kind}
          place={selected.place}
          onClose={() => setSelected(null)}
          onChanged={() => load()}
        />
      ) : null}

      {state.loading && !state.data ? <Loading label="Loading stores…" /> : null}
      <ErrorBanner error={state.error} onRetry={() => load()} />
      {state.data && stores.length === 0 && hubs.length === 0 ? (
        <EmptyState title="No matching stores or hubs" message="Try another name, address, or region." />
      ) : null}

      {stores.length ? <SectionTitle>Stores ({stores.length})</SectionTitle> : null}
      {stores.map((store) => (
        <PlaceRow
          key={store.id}
          place={store}
          onOpen={() => navigation.navigate('AdminDashboard', { storeId: store.id, storeName: store.name })}
          openLabel="Open admin view"
          onManage={() => setSelected({ kind: 'store', place: store })}
        />
      ))}
      {hubs.length ? <SectionTitle>Supply hubs ({hubs.length})</SectionTitle> : null}
      {hubs.map((hub) => (
        <PlaceRow key={hub.id} place={hub} onManage={() => setSelected({ kind: 'hub', place: hub })} />
      ))}
    </View>
  );
}

function statusText(place) {
  if (place.keyRevoked) return 'Off · key revoked';
  return place.isActive ? 'On' : 'Off';
}

function PlaceRow({ place, onOpen, openLabel, onManage }) {
  return (
    <Card>
      <Pressable
        accessibilityRole={onOpen ? 'button' : 'text'}
        accessibilityLabel={`${place.name}, Region ${place.region.name}, ${statusText(place)}`}
        onPress={onOpen}
        style={({ pressed }) => [styles.row, pressed && onOpen && styles.pressed]}
      >
        <Text style={styles.strong}>{place.name}</Text>
        <Muted>
          {place.address} · Region {place.region.name}
        </Muted>
        <Text style={place.isActive && !place.keyRevoked ? styles.on : styles.off}>Status: {statusText(place)}</Text>
      </Pressable>
      <Row style={styles.actions}>
        {onOpen ? <Button title={openLabel} onPress={onOpen} /> : null}
        <Button title="Status and key" variant="secondary" onPress={onManage} />
      </Row>
    </Card>
  );
}

// Turn a store on or off (UpdateStore), or revoke a store's or hub's key (RevokeNodeKey).
function PlaceActions({ kind, place, onClose, onChanged }) {
  const [mode, setMode] = useState('menu'); // 'menu' | 'revoke' | 'confirmRevoke'
  const [reason, setReason] = useState('');
  const [newKey, setNewKey] = useState('');
  const [state, setState] = useState({ busy: false, error: null, done: null });
  const label = `${kind === 'store' ? 'store' : 'hub'} ${place.name} (Region ${place.region.name})`;

  const run = async (action, done) => {
    setState({ busy: true, error: null, done: null });
    try {
      await action();
      setState({ busy: false, error: null, done });
      setMode('menu');
      onChanged();
    } catch (error) {
      setState({ busy: false, error, done: null });
    }
  };

  return (
    <Card style={styles.selected}>
      <SectionTitle>
        {kind === 'store' ? 'Store' : 'Hub'}: {place.name}
      </SectionTitle>
      <Muted>
        Region {place.region.name} · {statusText(place)}
      </Muted>
      <ErrorBanner error={state.error} />
      {state.done ? <Notice tone="success">{state.done}</Notice> : null}

      {mode === 'menu' ? (
        <Row style={styles.actions}>
          {kind === 'store' && !place.keyRevoked ? (
            <Button
              title={place.isActive ? 'Turn store off' : 'Turn store on'}
              variant="secondary"
              loading={state.busy}
              onPress={() =>
                run(
                  () => usersApi.updateStore(place.id, { isActive: !place.isActive }),
                  `${place.name} is now ${place.isActive ? 'off' : 'on'}.`,
                )
              }
            />
          ) : null}
          <Button title="Revoke key" variant="danger" onPress={() => setMode('revoke')} />
          <Button title="Close" variant="link" onPress={onClose} />
        </Row>
      ) : null}

      {mode !== 'menu' ? (
        <View style={styles.stack}>
          <TextField
            label="Why is the key revoked? (10 to 1,000 characters)"
            value={reason}
            onChangeText={setReason}
            multiline
            editable={mode === 'revoke'}
          />
          <TextField
            label="New public key (optional, Ed25519 PEM)"
            value={newKey}
            onChangeText={setNewKey}
            multiline
            autoCapitalize="none"
            editable={mode === 'revoke'}
            placeholder="Leave empty to keep the key revoked until the node is rebuilt"
          />
          {mode === 'revoke' ? (
            <Row style={styles.actions}>
              <Button title="Continue" variant="danger" onPress={() => setMode('confirmRevoke')} disabled={reason.trim().length < 10} />
              <Button title="Cancel" variant="secondary" onPress={() => setMode('menu')} />
            </Row>
          ) : (
            <View style={styles.confirm} accessibilityRole="alert">
              <Text style={styles.strong}>
                Revoke the key of {label}? It is turned off now, every node rejects its old key, and everyone signed
                in through it must sign in again.{newKey.trim() ? ' The new key replaces it, and the ' + kind + ' stays off until turned on.' : ''}
              </Text>
              <Row style={styles.actions}>
                <Button
                  title="Revoke key"
                  variant="danger"
                  loading={state.busy}
                  onPress={() =>
                    run(
                      () => usersApi.revokeNodeKey(place.nodeId, reason.trim(), newKey.trim() || null),
                      `The key of ${place.name} was revoked.`,
                    )
                  }
                />
                <Button title="Back" variant="secondary" onPress={() => setMode('revoke')} disabled={state.busy} />
              </Row>
            </View>
          )}
        </View>
      ) : null}
    </Card>
  );
}

const EMPTY_FORM = {
  name: '',
  regionId: null,
  address: '',
  latitude: '',
  longitude: '',
  timeZone: 'America/Denver',
  publicKey: '',
  days: [0, 1, 2, 3, 4, 5, 6],
  openTime: '08:00',
  closeTime: '22:00',
};

// RegisterStore / RegisterSupplyHub. Opening hours: the same open and close time on each chosen day.
function RegisterForm({ kind, regions }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [state, setState] = useState({ busy: false, error: null, result: null });
  const set = (field) => (value) => setForm((f) => ({ ...f, [field]: value }));
  const toggleDay = (day) =>
    setForm((f) => ({ ...f, days: f.days.includes(day) ? f.days.filter((d) => d !== day) : [...f.days, day].sort() }));

  const latitude = Number(form.latitude);
  const longitude = Number(form.longitude);
  const ready =
    form.name.trim() && form.regionId && form.address.trim() && form.latitude !== '' && form.longitude !== '' &&
    Number.isFinite(latitude) && Number.isFinite(longitude) && form.timeZone.trim() && form.publicKey.trim();

  const submit = async () => {
    setState({ busy: true, error: null, result: null });
    const body = {
      name: form.name.trim(),
      regionId: form.regionId,
      address: form.address.trim(),
      latitude,
      longitude,
      timeZone: form.timeZone.trim(),
      publicKey: form.publicKey,
    };
    try {
      const result =
        kind === 'store'
          ? await usersApi.registerStore({
              ...body,
              openingHours: form.days.map((dayOfWeek) => ({ dayOfWeek, openTime: form.openTime, closeTime: form.closeTime })),
            })
          : await usersApi.registerSupplyHub(body);
      setState({ busy: false, error: null, result });
      setForm(EMPTY_FORM);
    } catch (error) {
      setState({ busy: false, error, result: null }); // keep the form as typed
    }
  };

  return (
    <Card>
      <SectionTitle>{kind === 'store' ? 'Register a store' : 'Register a supply hub'}</SectionTitle>
      <Muted>
        {kind === 'store'
          ? 'New stores start turned off. Turn the store on from Stores and hubs once its node has synced.'
          : 'Each region has one supply hub.'}
      </Muted>
      {state.result ? <RegisterResult kind={kind} result={state.result} /> : null}
      <TextField label="Name" value={form.name} onChangeText={set('name')} />
      <Text style={styles.strong}>Region</Text>
      {regions.length ? (
        <ChipRow
          options={regions.map((r) => r.id)}
          value={form.regionId}
          onChange={set('regionId')}
          format={(id) => `Region ${regions.find((r) => r.id === id)?.name}`}
        />
      ) : (
        <Notice>Regions load with the store list. Open Stores and hubs first.</Notice>
      )}
      <TextField label="Address" value={form.address} onChangeText={set('address')} />
      <Row style={styles.actions}>
        <View style={styles.half}>
          <TextField label="Latitude" value={form.latitude} onChangeText={set('latitude')} keyboardType="numbers-and-punctuation" />
        </View>
        <View style={styles.half}>
          <TextField label="Longitude" value={form.longitude} onChangeText={set('longitude')} keyboardType="numbers-and-punctuation" />
        </View>
      </Row>
      <TextField label="Time zone (IANA, e.g. America/Denver)" value={form.timeZone} onChangeText={set('timeZone')} autoCapitalize="none" />
      {kind === 'store' ? (
        <>
          <Text style={styles.strong}>Open on</Text>
          <View style={styles.chips}>
            {DAYS.map((label, day) => (
              <Chip key={label} label={label} selected={form.days.includes(day)} onPress={() => toggleDay(day)} />
            ))}
          </View>
          <Row style={styles.actions}>
            <View style={styles.half}>
              <TextField label="Opens (HH:MM)" value={form.openTime} onChangeText={set('openTime')} />
            </View>
            <View style={styles.half}>
              <TextField label="Closes (HH:MM)" value={form.closeTime} onChangeText={set('closeTime')} />
            </View>
          </Row>
        </>
      ) : null}
      <TextField
        label="Node public key (Ed25519 PEM, from the node's setup)"
        value={form.publicKey}
        onChangeText={set('publicKey')}
        multiline
        autoCapitalize="none"
      />
      <ErrorBanner error={state.error} />
      <Button title={kind === 'store' ? 'Register store' : 'Register hub'} onPress={submit} loading={state.busy} disabled={!ready} />
    </Card>
  );
}

function RegisterResult({ kind, result }) {
  if (kind === 'store') {
    const hub = result.nearestHub;
    return (
      <View style={styles.stack}>
        <Notice tone="success">
          {result.store.name} is registered (turned off).
          {hub ? ` Nearest hub: ${hub.name}, ${Math.round(hub.distanceMiles)} miles.` : ''}
        </Notice>
        {result.warnings.map((w) => (
          <Notice key={w.code}>{w.message}</Notice>
        ))}
      </View>
    );
  }
  return (
    <View style={styles.stack}>
      <Notice tone="success">{result.hub.name} is registered.</Notice>
      {result.unreachableStores.length ? (
        <Notice>
          This hub is over 1,000 miles from:{' '}
          {result.unreachableStores.map((s) => `${s.name} (${Math.round(s.distanceMiles)} mi)`).join(', ')}.
        </Notice>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  stack: { gap: spacing.sm },
  hidden: { display: 'none' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  row: { gap: 2, borderRadius: radius.sm },
  pressed: { opacity: 0.7 },
  strong: { fontWeight: '700', color: colors.text },
  on: { color: colors.text },
  off: { color: colors.red, fontWeight: '700' },
  actions: { flexWrap: 'wrap', gap: spacing.sm },
  half: { flexGrow: 1, flexBasis: 140 },
  selected: { borderColor: colors.pink, borderWidth: 2 },
  confirm: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surface },
});
