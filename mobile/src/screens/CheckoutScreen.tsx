import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useEffect, useRef, useState } from 'react';
import { KeyboardAvoidingView, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { Schemas } from '@rise/api-client';
import { formatPrice } from '@rise/shared';

import { track } from '../analytics';
import { errorText } from '../api';
import { Header } from '../components/Header';
import { Button, Loading, styles as ui } from '../components/ui';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space } from '../theme';

type Quote = Schemas['Quote'];
const FIELDS = ['city', 'street', 'house', 'apartment', 'landmark'] as const;
type AddressFields = Record<(typeof FIELDS)[number], string>;
const EMPTY: AddressFields = { city: '', street: '', house: '', apartment: '', landmark: '' };

const uuid = () =>
  'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
    const r = (Math.random() * 16) | 0;
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
  });

export function CheckoutScreen() {
  const navigation = useNavigation<NativeStackNavigationProp<RootStack>>();
  const { api, dict, locale, user, reloadCart } = useSession();
  const insets = useSafeAreaInsets();
  const t = dict.checkout;
  const [quote, setQuote] = useState<Quote | null>(null);
  const [method, setMethod] = useState('');
  const [zone, setZone] = useState<number | null>(null);
  const [promo, setPromo] = useState('');
  const [payment, setPayment] = useState<'online' | 'cash'>('online');
  const [name, setName] = useState([user?.first_name, user?.last_name].filter(Boolean).join(' '));
  const [phone, setPhone] = useState(user?.phone ?? '');
  const [address, setAddress] = useState<AddressFields>(EMPTY);
  const [comment, setComment] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const key = useRef('');

  const load = useCallback(
    async (next: { method?: string; zone?: number | null; promo?: string } = {}) => {
      const body = {
        delivery_method: next.method ?? method,
        delivery_zone: next.zone === undefined ? zone : next.zone,
        promo_code: next.promo ?? promo,
      };
      const { data, error: apiError } = await api.POST('/api/v1/checkout/quote', { body });
      if (data) {
        setQuote(data);
      } else {
        setError(errorText(apiError, dict.errors));
      }
      return data;
    },
    [api, dict.errors, method, promo, zone],
  );

  useEffect(() => {
    void load().then(data => data && track('begin_checkout', { value: data.total }));
    void api.GET('/api/v1/me/addresses').then(({ data }) => {
      const saved = data?.find(item => item.is_default) ?? data?.[0];
      if (saved) {
        setAddress({ city: saved.city, street: saved.street, house: saved.house, apartment: saved.apartment ?? '', landmark: saved.landmark ?? '' });
        setComment(saved.comment ?? '');
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!quote) {
    return <Loading text={error || dict.app.loading} />;
  }
  const selected = quote.delivery_methods.find(item => item.code === method);
  const needsZone = (selected?.zones.length ?? 0) > 0;
  const needsAddress = selected?.kind === 'courier';

  const submit = async () => {
    const problems: Record<string, string> = {};
    if (!name.trim()) problems.contact_name = t.required;
    if (!selected) problems.delivery_method = t.chooseDelivery;
    if (needsZone && zone === null) problems.delivery_zone = t.chooseRegion;
    if (needsAddress) {
      for (const field of ['city', 'street', 'house'] as const) {
        if (!address[field].trim()) problems[field] = t.required;
      }
    }
    setErrors(problems);
    if (Object.keys(problems).length) {
      return;
    }
    setBusy(true);
    setError('');
    key.current ||= uuid();
    const { data, error: apiError, response } = await api.POST('/api/v1/orders', {
      params: { header: { 'Idempotency-Key': key.current } },
      body: {
        delivery_method: method,
        delivery_zone: zone,
        payment_method: payment,
        promo_code: quote.promo?.applied ? promo : '',
        contact_name: name,
        phone,
        comment,
        expected_total: quote.total,
        ...(needsAddress ? address : {}),
      },
    });
    setBusy(false);
    if (data) {
      void reloadCart();
      navigation.replace('Order', { number: data.order.number });
      if (data.payment_url) {
        // Страница Atmos открывается в браузере; вернувшись, покупатель увидит обновлённый статус.
        void Linking.openURL(data.payment_url);
      }
      return;
    }
    if (response.status === 409) {
      key.current = uuid();
      await load();
    }
    setError(errorText(apiError, dict.errors));
  };

  const field = (keyName: string, label: string, value: string, onChange: (v: string) => void, props: object = {}) => (
    <View key={keyName} style={styles.field}>
      <Text style={ui.label}>{label}</Text>
      <TextInput value={value} onChangeText={onChange} style={ui.input} accessibilityLabel={label} {...props} />
      {errors[keyName] ? <Text style={ui.error}>{errors[keyName]}</Text> : null}
    </View>
  );

  return (
    <KeyboardAvoidingView style={styles.screen} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Header title={t.title} />
      <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + space[8] }]} keyboardShouldPersistTaps="handled">
        {!quote.phone_verified ? <Text style={styles.warning}>{t.phoneRequired}</Text> : null}

        <Text style={styles.section}>{t.contact}</Text>
        {field('contact_name', t.name, name, setName, { autoComplete: 'name' })}
        {field('phone', t.phone, phone, setPhone, { keyboardType: 'phone-pad', autoComplete: 'tel' })}

        <Text style={styles.section}>{t.delivery}</Text>
        {quote.delivery_methods.map(option => (
          <Choice
            key={option.code}
            active={method === option.code}
            title={option.name}
            note={[option.eta, option.price === 0 ? t.free : option.price ? formatPrice(option.price, locale) : ''].filter(Boolean).join(' · ')}
            onPress={() => {
              setMethod(option.code);
              setZone(null);
              void load({ method: option.code, zone: null });
            }}
          />
        ))}
        {errors.delivery_method ? <Text style={ui.error}>{errors.delivery_method}</Text> : null}
        {needsZone ? (
          <View style={styles.zones}>
            <Text style={ui.label}>{t.region}</Text>
            {selected?.zones.map(item => (
              <Choice
                key={item.id}
                compact
                active={zone === item.id}
                title={item.name}
                note={item.price === 0 ? t.free : formatPrice(item.price, locale)}
                onPress={() => {
                  setZone(item.id);
                  void load({ zone: item.id });
                }}
              />
            ))}
            {errors.delivery_zone ? <Text style={ui.error}>{errors.delivery_zone}</Text> : null}
          </View>
        ) : null}
        {needsAddress ? FIELDS.map(name_ => field(name_, dict.account[name_], address[name_], v => setAddress({ ...address, [name_]: v }))) : null}
        {field('comment', t.comment, comment, setComment, { multiline: true })}

        <Text style={styles.section}>{t.payment}</Text>
        <Choice active={payment === 'online'} title={t.online} note={`${t.onlineNote} ${dict.app.payInBrowser}`} onPress={() => setPayment('online')} />
        <Choice active={payment === 'cash'} title={t.cash} note={t.cashNote} onPress={() => setPayment('cash')} />

        <View style={styles.promo}>
          <TextInput value={promo} onChangeText={setPromo} autoCapitalize="characters" placeholder={t.promo} placeholderTextColor={colors.muted} style={[ui.input, styles.flex]} accessibilityLabel={t.promo} />
          <Button kind="secondary" title={t.apply} onPress={() => void load({ promo })} disabled={!promo.trim()} />
        </View>
        {quote.promo ? <Text style={quote.promo.applied ? styles.muted : ui.error}>{quote.promo.applied ? `${t.promoApplied}: ${quote.promo.code}` : quote.promo.message}</Text> : null}

        <View style={styles.summary}>
          <Row label={dict.cart.subtotal} value={formatPrice(quote.subtotal, locale)} />
          {quote.discount > 0 ? <Row label={t.discount} value={`−${formatPrice(quote.discount, locale)}`} /> : null}
          <Row label={t.delivery} value={selected ? (quote.delivery_price === 0 ? t.free : formatPrice(quote.delivery_price, locale)) : t.chooseDelivery} />
          <Row label={dict.cart.total} value={formatPrice(quote.total, locale)} bold />
        </View>
        {error ? <Text accessibilityRole="alert" style={ui.error}>{error}</Text> : null}
        <Button title={busy ? t.placing : payment === 'online' ? t.placeOnline : t.placeCash} onPress={() => void submit()} busy={busy} disabled={!quote.phone_verified} />
        <Text style={styles.small}>{t.agree}</Text>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

function Choice({ active, title, note, onPress, compact }: { active: boolean; title: string; note?: string; onPress: () => void; compact?: boolean }) {
  return (
    <Pressable accessibilityRole="radio" accessibilityState={{ selected: active }} onPress={onPress} style={[styles.choice, compact && styles.compact, active && styles.choiceActive]}>
      <View style={[styles.dot, active && styles.dotActive]} />
      <View style={styles.flex}>
        <Text style={styles.choiceTitle}>{title}</Text>
        {note ? <Text style={styles.muted}>{note}</Text> : null}
      </View>
    </Pressable>
  );
}

function Row({ label, value, bold }: { label: string; value: string; bold?: boolean }) {
  return (
    <View style={styles.row}>
      <Text style={bold ? styles.bold : styles.muted}>{label}</Text>
      <Text style={bold ? styles.bold : styles.value}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  body: { padding: space[4], gap: space[3] },
  warning: { backgroundColor: colors.sandLight, padding: space[3], color: colors.ink },
  section: { fontSize: 18, fontWeight: '600', color: colors.ink, marginTop: space[4] },
  field: { gap: 2 },
  zones: { gap: space[2] },
  choice: { flexDirection: 'row', gap: space[3], padding: space[3], borderWidth: 1, borderColor: colors.lineStrong, borderRadius: 2, alignItems: 'flex-start' },
  compact: { paddingVertical: space[2] },
  choiceActive: { borderColor: colors.ink },
  dot: { width: 18, height: 18, borderRadius: 9, borderWidth: 1.5, borderColor: colors.graphite, marginTop: 2 },
  dotActive: { borderColor: colors.ink, borderWidth: 6 },
  choiceTitle: { fontSize: 15, fontWeight: '500', color: colors.ink },
  muted: { color: colors.graphite, fontSize: 13 },
  flex: { flex: 1 },
  promo: { flexDirection: 'row', gap: space[2], marginTop: space[3] },
  summary: { backgroundColor: colors.sandLight, padding: space[4], gap: space[2], marginTop: space[3] },
  row: { flexDirection: 'row', justifyContent: 'space-between' },
  value: { color: colors.ink },
  bold: { fontSize: 18, fontWeight: '600', color: colors.ink },
  small: { fontSize: 12, color: colors.graphite },
});
