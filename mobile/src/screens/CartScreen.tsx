import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useCallback, useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { Schemas } from '@rise/api-client';
import { formatPrice } from '@rise/shared';

import { errorText } from '../api';
import { Glass } from '../components/Glass';
import { Icon } from '../components/Icon';
import { Button, Empty, Loading } from '../components/ui';
import { animateLayout, FadeImage, RiseIn } from '../motion';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space, text } from '../theme';

export function CartScreen() {
  const navigation = useNavigation<NativeStackNavigationProp<RootStack>>();
  const { api, dict, locale, user, setCartCount } = useSession();
  const insets = useSafeAreaInsets();
  const [cart, setCart] = useState<Schemas['Cart'] | null>(null);
  const [error, setError] = useState('');
  const t = dict.cart;

  const apply = useCallback(
    (data: Schemas['Cart'] | undefined, apiError?: unknown) => {
      if (data) {
        // Позиция плавно уходит, итог и остальные строки съезжают на место.
        animateLayout();
        setCart(data);
        setCartCount(data.count);
        setError('');
      } else if (apiError) {
        setError(errorText(apiError, dict.errors));
      }
    },
    [dict.errors, setCartCount],
  );

  useFocusEffect(
    useCallback(() => {
      void api.GET('/api/v1/cart').then(({ data, error: apiError }) => apply(data, apiError));
    }, [api, apply]),
  );

  const update = async (id: number, quantity: number) => {
    const { data, error: apiError } = await api.PATCH('/api/v1/cart/items/{id}', { params: { path: { id } }, body: { quantity } });
    apply(data, apiError);
  };
  const remove = async (id: number) => {
    const { data, error: apiError } = await api.DELETE('/api/v1/cart/items/{id}', { params: { path: { id } } });
    apply(data, apiError);
  };

  if (!cart) {
    return <Loading text={t.loading} />;
  }

  return (
    <View style={styles.screen}>
      <FlatList
        data={cart.items}
        keyExtractor={item => String(item.id)}
        contentContainerStyle={{ paddingTop: insets.top + space[3], paddingBottom: insets.bottom + 200 }}
        ListHeaderComponent={
          <Text style={[text.display, styles.title]} accessibilityRole="header">
            {t.title}
          </Text>
        }
        ListEmptyComponent={
          <Empty text={t.empty}>
            <Button title={t.toCatalog} onPress={() => navigation.navigate('Main')} />
          </Empty>
        }
        renderItem={({ item }) => {
          const unavailable = item.notices.includes('unavailable');
          return (
            <View style={[styles.item, unavailable && styles.faded]}>
              <Pressable accessibilityRole="link" onPress={() => navigation.navigate('Product', { slug: item.product_slug, color: item.color.slug })} style={styles.photo}>
                {item.image ? <FadeImage source={{ uri: item.image }} style={styles.image} resizeMode="contain" /> : null}
              </Pressable>
              <View style={styles.info}>
                <View style={styles.rowBetween}>
                  <Text style={styles.name} numberOfLines={2}>
                    {item.name}
                  </Text>
                  <Pressable accessibilityRole="button" accessibilityLabel={`${t.remove}: ${item.name}`} hitSlop={10} onPress={() => void remove(item.id)}>
                    <Icon name="close" size={20} color={colors.graphite} />
                  </Pressable>
                </View>
                <Text style={styles.muted}>
                  {item.color.name}
                  {item.size ? ` · ${item.size}` : ''}
                </Text>
                {item.notices.map(code => (
                  <Text key={code} style={styles.notice}>
                    {t[code].replace('{price}', formatPrice(item.previous_price ?? 0, locale))}
                  </Text>
                ))}
                <View style={styles.rowBetween}>
                  {!unavailable ? (
                    <View style={styles.stepper}>
                      <Pressable accessibilityRole="button" accessibilityLabel={t.decrease} disabled={item.quantity <= 1} onPress={() => void update(item.id, item.quantity - 1)} style={styles.step}>
                        <Icon name="minus" size={18} />
                      </Pressable>
                      <Text style={styles.qty}>{item.quantity}</Text>
                      <Pressable accessibilityRole="button" accessibilityLabel={t.increase} disabled={item.quantity >= item.max_quantity} onPress={() => void update(item.id, item.quantity + 1)} style={styles.step}>
                        <Icon name="plus" size={18} />
                      </Pressable>
                    </View>
                  ) : (
                    <View />
                  )}
                  <Text style={styles.sum}>{formatPrice(item.line_total, locale)}</Text>
                </View>
              </View>
            </View>
          );
        }}
      />
      {cart.count > 0 ? (
        <RiseIn style={[styles.total, { bottom: insets.bottom + 92 }]}>
        <Glass style={styles.totalInner}>
          <View style={styles.rowBetween}>
            <Text style={styles.muted}>{t.total}</Text>
            <Text style={styles.totalSum}>{formatPrice(cart.subtotal, locale)}</Text>
          </View>
          {error ? <Text style={styles.notice}>{error}</Text> : null}
          <Button title={t.checkout} onPress={() => (user ? navigation.navigate('Checkout') : navigation.navigate('Auth', { mode: 'login' }))} />
        </Glass>
        </RiseIn>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  title: { paddingHorizontal: space[4], marginBottom: space[4] },
  item: { flexDirection: 'row', gap: space[3], paddingHorizontal: space[4], paddingVertical: space[3], borderBottomWidth: 1, borderColor: colors.line },
  faded: { opacity: 0.55 },
  photo: { width: 92, height: 120, backgroundColor: colors.sand },
  image: { flex: 1, margin: 8 },
  info: { flex: 1, gap: space[1] },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: space[2] },
  name: { flex: 1, fontSize: 15, color: colors.ink, fontWeight: '500' },
  muted: { color: colors.graphite, fontSize: 13 },
  notice: { color: colors.kraftDark, fontSize: 13 },
  stepper: { flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderColor: colors.lineStrong, borderRadius: 999, marginTop: space[2] },
  step: { width: 44, height: 40, alignItems: 'center', justifyContent: 'center' },
  qty: { width: 24, textAlign: 'center', fontWeight: '600', color: colors.ink },
  sum: { fontWeight: '600', color: colors.ink },
  total: { position: 'absolute', left: space[3], right: space[3] },
  totalInner: { borderRadius: 24, padding: space[3], gap: space[2] },
  totalSum: { fontSize: 20, fontWeight: '600', color: colors.ink },
});
