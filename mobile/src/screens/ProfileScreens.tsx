import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Alert, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { Schemas } from '@rise/api-client';
import { formatPhone, LOCALE_LABELS, LOCALES } from '@rise/shared';

import { errorText } from '../api';
import { APP_VERSION } from '../config';
import { Header } from '../components/Header';
import { Icon } from '../components/Icon';
import { Button, Empty, styles as ui } from '../components/ui';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space, text } from '../theme';

type Nav = NativeStackNavigationProp<RootStack>;

function Row({ title, onPress, note }: { title: string; onPress: () => void; note?: string }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} style={styles.row}>
      <Text style={styles.rowText}>{title}</Text>
      <View style={styles.rowRight}>
        {note ? <Text style={styles.muted}>{note}</Text> : null}
        <Icon name="chevron" size={18} color={colors.graphite} />
      </View>
    </Pressable>
  );
}

export function ProfileScreen() {
  const navigation = useNavigation<Nav>();
  const { dict, user } = useSession();
  const insets = useSafeAreaInsets();
  return (
    <ScrollView style={styles.screen} contentContainerStyle={{ paddingTop: insets.top + space[3], paddingBottom: insets.bottom + 120 }}>
      <Text style={[text.display, styles.pad]} accessibilityRole="header">
        {dict.account.title}
      </Text>
      {user ? (
        <View style={[styles.pad, styles.card]}>
          <Text style={styles.name}>{[user.first_name, user.last_name].filter(Boolean).join(' ') || formatPhone(user.phone ?? '')}</Text>
          <Text style={styles.muted}>{user.phone ? formatPhone(user.phone) : dict.account.phoneMissing}</Text>
          {!user.phone_verified ? <PhoneVerify /> : null}
        </View>
      ) : (
        <View style={[styles.pad, styles.card]}>
          <Text style={styles.rowText}>{dict.account.loginRequired}</Text>
          <Button title={dict.auth.login} onPress={() => navigation.navigate('Auth', { mode: 'login' })} />
        </View>
      )}
      <View style={styles.list}>
        {user ? <Row title={dict.orders.title} onPress={() => navigation.navigate('Orders')} /> : null}
        <Row title={dict.wishlist.title} onPress={() => navigation.navigate('Wishlist')} />
        <Row title={dict.tryon.looks} onPress={() => navigation.navigate('Looks')} />
        {user ? <Row title={dict.app.addresses} onPress={() => navigation.navigate('Addresses')} /> : null}
        <Row title={dict.app.settings} onPress={() => navigation.navigate('Settings')} />
      </View>
    </ScrollView>
  );
}

function PhoneVerify() {
  const { api, dict, signIn } = useSession();
  const [phone, setPhone] = useState('+998 ');
  const [code, setCode] = useState('');
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  const submit = async () => {
    setError('');
    if (!sent) {
      const { data, error: apiError } = await api.POST('/api/v1/me/phone/request-code', { body: { phone } });
      return data ? setSent(true) : setError(errorText(apiError, dict.errors));
    }
    const { data, error: apiError } = await api.POST('/api/v1/me/phone/confirm', { body: { phone, code } });
    return data ? signIn(data) : setError(errorText(apiError, dict.errors));
  };
  return (
    <View style={styles.form}>
      <TextInput value={phone} onChangeText={setPhone} editable={!sent} keyboardType="phone-pad" style={ui.input} accessibilityLabel={dict.auth.phone} />
      {sent ? <TextInput value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={6} textContentType="oneTimeCode" style={ui.input} accessibilityLabel={dict.auth.code} placeholder={dict.auth.code} /> : null}
      {error ? <Text style={ui.error}>{error}</Text> : null}
      <Button title={sent ? dict.auth.continue : dict.account.verifyPhone} onPress={() => void submit()} />
    </View>
  );
}

export function SettingsScreen() {
  const navigation = useNavigation<Nav>();
  const { api, dict, locale, setLocale, user, signOut } = useSession();
  const queryClient = useQueryClient();
  const insets = useSafeAreaInsets();
  const config = useQuery({ queryKey: ['app-config', locale], queryFn: async () => (await api.GET('/api/v1/app/config')).data ?? null });
  const pushReady = !!config.data?.features.push;
  const [error, setError] = useState('');

  const deleteAccount = () =>
    Alert.alert(dict.account.deleteAccount, dict.account.deleteConfirm, [
      { text: dict.account.cancel, style: 'cancel' },
      {
        text: dict.account.confirmDelete,
        style: 'destructive',
        onPress: async () => {
          const { error: apiError } = await api.DELETE('/api/v1/me');
          if (apiError) {
            setError(errorText(apiError, dict.errors));
            return;
          }
          await signOut();
          queryClient.clear();
          navigation.navigate('Main');
        },
      },
    ]);

  return (
    <View style={styles.screen}>
      <Header title={dict.app.settings} />
      <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + space[8] }]}>
        <Text style={ui.label}>{dict.app.language}</Text>
        <View style={styles.wrap}>
          {LOCALES.map(item => (
            <Pressable
              key={item}
              accessibilityRole="radio"
              accessibilityState={{ selected: locale === item }}
              onPress={() => {
                void setLocale(item);
                queryClient.invalidateQueries();
              }}
              style={[styles.chip, locale === item && styles.chipActive]}
            >
              <Text style={[styles.rowText, locale === item && { color: colors.white }]}>{LOCALE_LABELS[item]}</Text>
            </Pressable>
          ))}
        </View>

        <View style={styles.toggle}>
          <Text style={[styles.rowText, styles.flex]}>{dict.app.pushOrders}</Text>
          <Switch value={pushReady} disabled accessibilityLabel={dict.app.pushOrders} />
        </View>
        <View style={styles.toggle}>
          <Text style={[styles.rowText, styles.flex]}>{dict.app.pushMarketing}</Text>
          <Switch value={false} disabled accessibilityLabel={dict.app.pushMarketing} />
        </View>
        {!pushReady ? <Text style={styles.muted}>{dict.app.pushNote}</Text> : null}

        {user ? (
          <>
            <Button kind="secondary" title={dict.app.signOut} onPress={() => void signOut().then(() => navigation.navigate('Main'))} style={styles.gap} />
            <Button kind="ghost" title={dict.account.deleteAccount} onPress={deleteAccount} />
            {error ? <Text style={ui.error}>{error}</Text> : null}
          </>
        ) : null}
        <Text style={[styles.muted, styles.gap]}>
          {dict.app.version} {APP_VERSION}
        </Text>
      </ScrollView>
    </View>
  );
}

type Address = Schemas['Address'];
type AddressForm = Omit<Address, 'id'>;
const EMPTY: AddressForm = { label: '', city: '', street: '', house: '', apartment: '', landmark: '', comment: '', is_default: false };
const FIELDS = ['city', 'street', 'house', 'apartment', 'landmark', 'comment'] as const;

export function AddressesScreen() {
  const { api, dict, locale } = useSession();
  const insets = useSafeAreaInsets();
  const t = dict.account;
  const list = useQuery({ queryKey: ['addresses', locale], queryFn: async () => (await api.GET('/api/v1/me/addresses')).data ?? [] });
  const [editing, setEditing] = useState<number | 'new' | null>(null);
  const [form, setForm] = useState<AddressForm>(EMPTY);
  const [error, setError] = useState('');

  const save = async () => {
    const result =
      editing === 'new'
        ? await api.POST('/api/v1/me/addresses', { body: form })
        : await api.PATCH('/api/v1/me/addresses/{id}', { params: { path: { id: editing as number } }, body: form });
    const failure = (result as { error?: unknown }).error;
    if (failure) {
      setError(errorText(failure, dict.errors));
      return;
    }
    setEditing(null);
    void list.refetch();
  };
  const remove = async (id: number) => {
    await api.DELETE('/api/v1/me/addresses/{id}', { params: { path: { id } } });
    void list.refetch();
  };

  return (
    <View style={styles.screen}>
      <Header title={dict.app.addresses} />
      <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + space[8] }]} keyboardShouldPersistTaps="handled">
        {editing === null ? (
          <>
            {(list.data ?? []).length === 0 && !list.isLoading ? <Empty text={t.noAddresses} /> : null}
            {(list.data ?? []).map(item => (
              <View key={item.id} style={styles.card}>
                <Text style={styles.rowText}>{[item.city, item.street, item.house, item.apartment].filter(Boolean).join(', ')}</Text>
                {item.is_default ? <Text style={styles.muted}>{t.default}</Text> : null}
                <View style={styles.wrap}>
                  <Button kind="secondary" title={t.edit} onPress={() => { setForm({ ...EMPTY, ...item }); setEditing(item.id); }} />
                  <Button kind="ghost" title={t.delete} onPress={() => void remove(item.id)} />
                </View>
              </View>
            ))}
            <Button title={t.addAddress} onPress={() => { setForm(EMPTY); setEditing('new'); }} />
          </>
        ) : (
          <>
            {FIELDS.map(field => (
              <View key={field} style={styles.form}>
                <Text style={ui.label}>{t[field]}</Text>
                <TextInput value={form[field] ?? ''} onChangeText={value => setForm({ ...form, [field]: value })} style={ui.input} accessibilityLabel={t[field]} />
              </View>
            ))}
            <View style={styles.toggle}>
              <Text style={[styles.rowText, styles.flex]}>{t.makeDefault}</Text>
              <Switch value={!!form.is_default} onValueChange={value => setForm({ ...form, is_default: value })} accessibilityLabel={t.makeDefault} />
            </View>
            {error ? <Text style={ui.error}>{error}</Text> : null}
            <Button title={t.save} onPress={() => void save()} />
            <Button kind="ghost" title={t.cancel} onPress={() => setEditing(null)} />
          </>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  pad: { marginHorizontal: space[4] },
  card: { backgroundColor: colors.sandLight, padding: space[4], gap: space[2], marginTop: space[4] },
  name: { fontSize: 18, fontWeight: '600', color: colors.ink },
  muted: { color: colors.graphite, fontSize: 13 },
  list: { marginTop: space[6], borderTopWidth: 1, borderColor: colors.line },
  row: { minHeight: 56, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingHorizontal: space[4], borderBottomWidth: 1, borderColor: colors.line },
  rowRight: { flexDirection: 'row', alignItems: 'center', gap: space[2] },
  rowText: { fontSize: 16, color: colors.ink },
  form: { gap: space[2] },
  body: { padding: space[4], gap: space[3] },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space[2] },
  chip: { minHeight: 44, paddingHorizontal: space[4], borderRadius: 999, borderWidth: 1, borderColor: colors.lineStrong, justifyContent: 'center' },
  chipActive: { backgroundColor: colors.ink, borderColor: colors.ink },
  toggle: { flexDirection: 'row', alignItems: 'center', minHeight: 52, gap: space[3] },
  flex: { flex: 1 },
  gap: { marginTop: space[6] },
});
