import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { Schemas } from '@rise/api-client';

import { FadeImage, PressableScale } from '../motion';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space } from '../theme';
import { Icon } from './Icon';
import { Price } from './ui';

export function ProductCard({ product, width }: { product: Schemas['ProductCard']; width: number }) {
  const navigation = useNavigation<NativeStackNavigationProp<RootStack>>();
  const locale = useSession(state => state.locale);
  const dict = useSession(state => state.dict);
  const liked = useSession(state => state.wishlist.has(product.slug));
  const toggleWish = useSession(state => state.toggleWish);

  return (
    <PressableScale
      scaleTo={0.97}
      accessibilityRole="link"
      accessibilityLabel={product.name}
      onPress={() => navigation.navigate('Product', { slug: product.slug })}
      style={{ width }}
    >
      <View style={[styles.photo, { height: width * 1.33 }]}>
        {product.image ? (
          <FadeImage source={{ uri: product.image }} style={styles.image} resizeMode="contain" />
        ) : null}
        {product.is_new ? <Text style={styles.badge}>{dict.card.new}</Text> : null}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={liked ? dict.wishlist.remove : dict.wishlist.add}
          hitSlop={8}
          onPress={() => void toggleWish(product.slug)}
          style={styles.heart}
        >
          <Icon name="heart" size={20} filled={liked} />
        </Pressable>
      </View>
      <Text numberOfLines={2} style={styles.name}>
        {product.name}
      </Text>
      <Price value={product.price} old={product.old_price} locale={locale} size={14} />
      {!product.in_stock ? <Text style={styles.out}>{dict.card.outOfStock}</Text> : null}
    </PressableScale>
  );
}

const styles = StyleSheet.create({
  photo: { backgroundColor: colors.sand, marginBottom: space[2] },
  image: { flex: 1, margin: '10%' },
  badge: {
    position: 'absolute',
    top: space[2],
    left: space[2],
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 1,
    textTransform: 'uppercase',
    color: colors.ink,
  },
  heart: { position: 'absolute', top: space[1], right: space[1], padding: space[2] },
  name: { fontSize: 14, color: colors.ink, marginBottom: 2 },
  out: { fontSize: 12, color: colors.muted, marginTop: 2 },
});
