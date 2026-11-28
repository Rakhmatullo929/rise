import { useNavigation, useRoute, type RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Alert, AppState, FlatList, Linking, Pressable, RefreshControl, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { formatPrice } from '@rise/shared';

import { errorText } from '../api';
import { Header } from '../components/Header';
import { ProductCard } from '../components/ProductCard';
import { Button, Empty, Loading } from '../components/ui';
import { FadeImage } from '../motion';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space } from '../theme';

const date = (value: string, locale: string) =>
  new Date(value).toLocaleString(locale === 'uz' ? 'uz-Latn' : locale, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });

export function OrdersScreen() {
  const navigation = useNavigation<NativeStackNavigationProp<RootStack>>();
  const { api, dict, locale } = useSession();
  const orders = useQuery({
    queryKey: ['orders', locale],
    queryFn: async () => (await api.GET('/api/v1/orders', { params: { query: { page_size: 50 } } })).data?.results ?? [],
  });
  return (
    <View style={styles.screen}>
      <Header title={dict.orders.title} />
      <FlatList
        data={orders.data ?? []}
        keyExtractor={item => item.number}
        refreshControl={<RefreshControl refreshing={orders.isRefetching} onRefresh={() => void orders.refetch()} />}
        ListEmptyComponent={orders.isLoading ? <Loading /> : <Empty text={dict.orders.empty} />}
        renderItem={({ item }) => (
          <Pressable accessibilityRole="link" onPress={() => navigation.navigate('Order', { number: item.number })} style={styles.row}>
            <View style={styles.flex}>
              <Text style={styles.bold}>
                {dict.orders.order} {item.number}
              </Text>
              <Text style={styles.muted}>{date(item.created_at, locale)}</Text>
            </View>
            <View style={styles.right}>
              <Text style={styles.status}>{dict.orders.status[item.status]}</Text>
              <Text style={styles.bold}>{formatPrice(item.total, locale)}</Text>
            </View>
          </Pressable>
        )}
      />
    </View>
  );
}

const STEPS = ['created', 'paid', 'assembling', 'shipped', 'delivered'] as const;

export function OrderScreen() {
  const { params } = useRoute<RouteProp<RootStack, 'Order'>>();
  const { api, dict, locale, reloadCart } = useSession();
  const insets = useSafeAreaInsets();
  const [message, setMessage] = useState('');
  const t = dict.orders;
  const order = useQuery({
    queryKey: ['order', params.number],
    queryFn: async () => (await api.GET('/api/v1/orders/{number}', { params: { path: { number: params.number } } })).data ?? null,
    // Пока заказ ждёт оплату — сверяемся каждые 3 секунды: статус меняет только сервер.
    refetchInterval: query => (query.state.data?.status === 'awaiting_payment' ? 3000 : false),
  });

  useEffect(() => {
    const sub = AppState.addEventListener('change', state => state === 'active' && void order.refetch());
    return () => sub.remove();
  }, [order]);

  const data = order.data;
  if (!data) {
    return order.isLoading ? <Loading /> : <Empty text={t.notFound} />;
  }
  const reached = new Set(data.history.map(item => item.status));
  const closed = data.status === 'cancelled' || data.status === 'returned';
  const steps = STEPS.filter(step => step !== 'paid' || data.payment_method === 'online');

  const pay = async () => {
    const { data: link, error } = await api.POST('/api/v1/orders/{number}/pay', { params: { path: { number: data.number } } });
    if (link) {
      void Linking.openURL(link.payment_url);
    } else {
      setMessage(errorText(error, dict.errors));
    }
  };
  const cancel = () =>
    Alert.alert(t.cancel, t.cancelConfirm, [
      { text: dict.app.close, style: 'cancel' },
      {
        text: t.cancel,
        style: 'destructive',
        onPress: async () => {
          const { error } = await api.POST('/api/v1/orders/{number}/cancel', { params: { path: { number: data.number } } });
          if (error) setMessage(errorText(error, dict.errors));
          void order.refetch();
        },
      },
    ]);
  const repeat = async () => {
    const { data: result } = await api.POST('/api/v1/orders/{number}/repeat', { params: { path: { number: data.number } } });
    if (result) {
      void reloadCart();
      setMessage(t.repeated.replace('{added}', String(result.added)).replace('{skipped}', String(result.skipped)));
    }
  };

  return (
    <View style={styles.screen}>
      <Header title={`${t.order} ${data.number}`} />
      <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + space[8] }]} refreshControl={<RefreshControl refreshing={order.isRefetching} onRefresh={() => void order.refetch()} />}>
        <View style={styles.rowPlain}>
          <Text style={styles.muted}>{date(data.created_at, locale)}</Text>
          <Text style={[styles.badge, closed && styles.badgeClosed]}>{t.status[data.status]}</Text>
        </View>
        {data.status === 'awaiting_payment' ? (
          <View style={styles.pay}>
            <Text style={styles.text}>{t.payDeadline}</Text>
            <Button title={`${t.pay} ${formatPrice(data.total, locale)}`} onPress={() => void pay()} />
          </View>
        ) : null}
        {!closed ? (
          <View style={styles.steps}>
            {steps.map(step => {
              const done = reached.has(step) || (step === 'created' && reached.has('awaiting_payment'));
              return (
                <View key={step} style={styles.step}>
                  <View style={[styles.stepBar, done && styles.stepDone]} />
                  <Text style={[styles.stepText, done && styles.bold]} numberOfLines={2}>
                    {t.status[step]}
                  </Text>
                </View>
              );
            })}
          </View>
        ) : null}
        {data.items.map(item => (
          <View key={item.id} style={styles.item}>
            <View style={styles.thumb}>{item.image ? <FadeImage source={{ uri: item.image }} style={styles.flex} resizeMode="contain" /> : null}</View>
            <View style={styles.flex}>
              <Text style={styles.text}>{item.name}</Text>
              <Text style={styles.muted}>
                {item.color}
                {item.size ? ` · ${item.size}` : ''} · {item.quantity} × {formatPrice(item.price, locale)}
              </Text>
            </View>
          </View>
        ))}
        <View style={styles.summary}>
          <Text style={styles.muted}>{t.delivery}</Text>
          <Text style={styles.text}>
            {data.delivery.name}
            {data.delivery.zone ? ` — ${data.delivery.zone}` : ''}
          </Text>
          {data.delivery.address ? <Text style={styles.text}>{data.delivery.address}</Text> : null}
          <Text style={[styles.muted, styles.gap]}>{t.payment}</Text>
          <Text style={styles.text}>{t.method[data.payment_method]}</Text>
          <View style={[styles.rowPlain, styles.gap]}>
            <Text style={styles.bold}>{t.total}</Text>
            <Text style={styles.bold}>{formatPrice(data.total, locale)}</Text>
          </View>
        </View>
        {message ? <Text style={styles.text}>{message}</Text> : null}
        <Button kind="secondary" title={t.repeat} onPress={() => void repeat()} />
        {data.can_cancel ? <Button kind="ghost" title={t.cancel} onPress={cancel} /> : null}
      </ScrollView>
    </View>
  );
}

export function WishlistScreen() {
  const { api, dict, locale } = useSession();
  const { width } = useWindowDimensions();
  const card = (width - space[4] * 2 - space[3]) / 2;
  const wishlist = useQuery({ queryKey: ['wishlist', locale], queryFn: async () => (await api.GET('/api/v1/wishlist')).data ?? [] });
  const liked = useSession(state => state.wishlist);
  const items = (wishlist.data ?? []).filter(item => liked.has(item.slug));
  return (
    <View style={styles.screen}>
      <Header title={dict.wishlist.title} />
      <FlatList
        data={items}
        keyExtractor={item => item.slug}
        numColumns={2}
        columnWrapperStyle={styles.grid}
        renderItem={({ item }) => <ProductCard product={item} width={card} />}
        ListEmptyComponent={wishlist.isLoading ? <Loading /> : <Empty text={dict.wishlist.empty} />}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  flex: { flex: 1 },
  row: { flexDirection: 'row', padding: space[4], borderBottomWidth: 1, borderColor: colors.line, gap: space[3] },
  rowPlain: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  right: { alignItems: 'flex-end', gap: 2 },
  bold: { fontWeight: '600', color: colors.ink, fontSize: 15 },
  muted: { color: colors.graphite, fontSize: 13 },
  status: { fontSize: 13, color: colors.ink },
  text: { fontSize: 15, color: colors.ink },
  body: { padding: space[4], gap: space[4] },
  badge: { backgroundColor: colors.ink, color: colors.white, paddingHorizontal: space[3], paddingVertical: 4, borderRadius: 999, overflow: 'hidden', fontSize: 13, fontWeight: '600' },
  badgeClosed: { backgroundColor: colors.line, color: colors.graphite },
  pay: { borderWidth: 1, borderColor: colors.ink, padding: space[4], gap: space[3] },
  steps: { flexDirection: 'row', gap: space[1] },
  step: { flex: 1, gap: space[1] },
  stepBar: { height: 3, backgroundColor: colors.line },
  stepDone: { backgroundColor: colors.ink },
  stepText: { fontSize: 11, color: colors.graphite },
  item: { flexDirection: 'row', gap: space[3], alignItems: 'center' },
  thumb: { width: 60, height: 76, backgroundColor: colors.sand, padding: 4 },
  summary: { backgroundColor: colors.sandLight, padding: space[4], gap: 2 },
  gap: { marginTop: space[3] },
  grid: { paddingHorizontal: space[4], gap: space[3], marginBottom: space[6] },
});
