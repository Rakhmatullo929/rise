import { useNavigation, useRoute, type RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { FlatList, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { track } from '../analytics';
import { errorText } from '../api';
import { Glass } from '../components/Glass';
import { Header } from '../components/Header';
import { Icon } from '../components/Icon';
import { Button, Empty, Loading, Price } from '../components/ui';
import { animateLayout, FadeImage, PressableScale, RiseIn } from '../motion';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space } from '../theme';

export function ProductScreen() {
  const { params } = useRoute<RouteProp<RootStack, 'Product'>>();
  const navigation = useNavigation<NativeStackNavigationProp<RootStack>>();
  const { api, locale, dict, setCartCount, toggleWish } = useSession();
  const liked = useSession(state => state.wishlist.has(params.slug));
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const [colorSlug, setColorSlug] = useState(params.color);
  const [size, setSize] = useState<string | null>(null);
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  const query = useQuery({
    queryKey: ['product', locale, params.slug],
    queryFn: async () => (await api.GET('/api/v1/catalog/products/{slug}', { params: { path: { slug: params.slug } } })).data ?? null,
  });
  useEffect(() => {
    track('product_view', { product_slug: params.slug });
  }, [params.slug]);

  const product = query.data;
  if (query.isLoading) {
    return <Loading text={dict.app.loading} />;
  }
  if (!product) {
    return (
      <View style={styles.screen}>
        <Header />
        <Empty text={dict.notFound.title} />
      </View>
    );
  }

  const color = product.colors.find(c => c.slug === colorSlug) ?? product.colors[0];
  const variants = product.variants.filter(v => v.color === color?.slug);
  const hasSizes = product.sizes.length > 0;
  const selected = hasSizes ? variants.find(v => v.size === size) : variants[0];
  const price = selected?.price ?? variants[0]?.price ?? product.price;
  const oldPrice = selected?.old_price ?? variants[0]?.old_price ?? product.old_price;

  const addToCart = async () => {
    if (hasSizes && !size) {
      setNotice(dict.product.chooseSize);
      return;
    }
    if (!selected) {
      return;
    }
    setBusy(true);
    const { data, error } = await api.POST('/api/v1/cart/items', { body: { variant_id: selected.id, quantity: 1 } });
    setBusy(false);
    if (data) {
      setCartCount(data.count);
      animateLayout();
      setNotice(dict.cart.added);
      track('add_to_cart', { product_slug: product.slug, value: selected.price });
    } else {
      setNotice(errorText(error, dict.errors));
    }
  };

  const sections = [
    [dict.product.description, product.description],
    [dict.product.composition, [product.composition, product.care].filter(Boolean).join('\n\n')],
    [dict.product.fit, product.fit],
  ].filter(([, body]) => body);

  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={{ paddingBottom: insets.bottom + 170 }}>
        <View style={{ backgroundColor: colors.sand, paddingTop: insets.top + 56 }}>
          <FlatList
            horizontal
            pagingEnabled
            showsHorizontalScrollIndicator={false}
            data={color?.images ?? []}
            keyExtractor={uri => uri}
            renderItem={({ item }) => (
              <FadeImage source={{ uri: item }} style={{ width, height: width * 1.15 }} resizeMode="contain" accessibilityLabel={product.name} />
            )}
          />
        </View>
        <View style={styles.body}>
          <Text style={styles.name} accessibilityRole="header">
            {product.name}
          </Text>
          <Price value={price} old={oldPrice} locale={locale} size={18} />

          {product.colors.length > 1 ? (
            <View style={styles.block}>
              <Text style={styles.label}>
                {dict.product.color}: {color?.name}
              </Text>
              <View style={styles.wrap}>
                {product.colors.map(c => (
                  <Pressable
                    key={c.slug}
                    accessibilityRole="radio"
                    accessibilityLabel={c.name}
                    accessibilityState={{ selected: c.slug === color?.slug }}
                    onPress={() => {
                      animateLayout();
                      setColorSlug(c.slug);
                      setSize(null);
                    }}
                    style={[styles.swatch, { backgroundColor: c.hex }, c.slug === color?.slug && styles.swatchActive]}
                  />
                ))}
              </View>
            </View>
          ) : null}

          {hasSizes ? (
            <View style={styles.block}>
              <Text style={styles.label}>{dict.product.size}</Text>
              <View style={styles.wrap}>
                {product.sizes.map(value => {
                  const variant = variants.find(v => v.size === value);
                  const out = !variant || variant.stock_level === 'out';
                  const active = size === value;
                  return (
                    <Pressable
                      key={value}
                      accessibilityRole="radio"
                      accessibilityLabel={out ? `${value}, ${dict.product.outOfStock}` : value}
                      accessibilityState={{ selected: active, disabled: out }}
                      disabled={out}
                      onPress={() => {
                        animateLayout();
                        setSize(value);
                      }}
                      style={[styles.size, active && styles.sizeActive, out && styles.sizeOut]}
                    >
                      <Text style={[styles.sizeText, active && { color: colors.white }, out && styles.strike]}>{value}</Text>
                    </Pressable>
                  );
                })}
              </View>
              {selected?.stock_level === 'low' ? <Text style={styles.low}>{dict.product.lowStock}</Text> : null}
            </View>
          ) : null}

          {color?.tryon_available ? (
            <Button
              kind="kraft"
              title={dict.tryon.cta}
              onPress={() => navigation.navigate('TryOn', { slug: product.slug, color: color.slug })}
              style={styles.block}
            />
          ) : null}

          {sections.map(([title, body]) => (
            <View key={title} style={styles.section}>
              <Text style={styles.sectionTitle}>{title}</Text>
              <Text style={styles.text}>{body}</Text>
            </View>
          ))}
        </View>
      </ScrollView>

      <View style={styles.top} pointerEvents="box-none">
        <Header
          right={
            <PressableScale scaleTo={0.85} accessibilityRole="button" accessibilityLabel={liked ? dict.wishlist.remove : dict.wishlist.add} onPress={() => void toggleWish(product.slug)}>
              <Glass interactive style={styles.round}>
                <Icon name="heart" filled={liked} size={22} />
              </Glass>
            </PressableScale>
          }
        />
      </View>

      <Glass style={[styles.buy, { bottom: insets.bottom + space[3] }]}>
        {notice ? (
          <RiseIn key={notice}>
            <Text accessibilityRole="alert" style={styles.notice}>
              {notice}
            </Text>
          </RiseIn>
        ) : null}
        <Button
          title={`${dict.product.addToCart} · ${price.toLocaleString('ru-RU')}`}
          onPress={() => void addToCart()}
          busy={busy}
          disabled={!hasSizes && selected?.stock_level === 'out'}
        />
      </Glass>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  top: { position: 'absolute', top: 0, left: 0, right: 0 },
  round: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  body: { padding: space[4], gap: space[3] },
  name: { fontSize: 22, fontWeight: '600', color: colors.ink, letterSpacing: -0.4 },
  block: { marginTop: space[3] },
  label: { fontSize: 14, color: colors.graphite, marginBottom: space[2] },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space[2] },
  swatch: { width: 40, height: 40, borderRadius: 20, borderWidth: 1, borderColor: colors.lineStrong },
  swatchActive: { borderWidth: 3, borderColor: colors.ink },
  size: { minWidth: 52, minHeight: 44, borderWidth: 1, borderColor: colors.lineStrong, borderRadius: 2, alignItems: 'center', justifyContent: 'center', paddingHorizontal: space[3] },
  sizeActive: { backgroundColor: colors.ink, borderColor: colors.ink },
  sizeOut: { opacity: 0.4 },
  sizeText: { fontSize: 15, color: colors.ink },
  strike: { textDecorationLine: 'line-through' },
  low: { color: colors.kraftDark, marginTop: space[2] },
  section: { borderTopWidth: 1, borderColor: colors.line, paddingTop: space[4], marginTop: space[3], gap: space[2] },
  sectionTitle: { fontSize: 16, fontWeight: '600', color: colors.ink },
  text: { fontSize: 15, lineHeight: 22, color: colors.ink },
  buy: { position: 'absolute', left: space[3], right: space[3], borderRadius: 24, padding: space[2], gap: space[2] },
  notice: { textAlign: 'center', color: colors.ink, paddingTop: space[1] },
});
