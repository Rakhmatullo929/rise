import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useQuery } from '@tanstack/react-query';
import { Linking, Pressable, RefreshControl, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { formatPhone } from '@rise/shared';

import { Glass } from '../components/Glass';
import { Icon } from '../components/Icon';
import { ProductCard } from '../components/ProductCard';
import { Loading } from '../components/ui';
import { FadeImage } from '../motion';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space, text } from '../theme';

export function HomeScreen() {
  const navigation = useNavigation<NativeStackNavigationProp<RootStack>>();
  const { api, locale, dict } = useSession();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const card = (width - space[4] * 2 - space[3]) / 2;
  const home = useQuery({
    queryKey: ['home', locale],
    queryFn: async () => (await api.GET('/api/v1/content/home')).data ?? null,
  });
  const config = useQuery({
    queryKey: ['app-config', locale],
    queryFn: async () => (await api.GET('/api/v1/app/config')).data ?? null,
  });
  const banner = home.data?.banners[0];

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={{ paddingBottom: insets.bottom + 120 }}
      refreshControl={<RefreshControl refreshing={home.isRefetching} onRefresh={() => void home.refetch()} />}
    >
      <View style={[styles.hero, { paddingTop: insets.top + space[3] }]}>
        <View style={styles.topRow}>
          <Text style={styles.logo} accessibilityRole="header">
            RISE
          </Text>
          <Pressable accessibilityRole="button" accessibilityLabel={dict.search.title} onPress={() => navigation.navigate('Search')}>
            <Glass interactive style={styles.round}>
              <Icon name="search" size={22} />
            </Glass>
          </Pressable>
        </View>
        {banner?.eyebrow ? <Text style={[text.caption, styles.eyebrow]}>{banner.eyebrow}</Text> : null}
        <Text style={text.display}>{banner?.title ?? dict.meta.title}</Text>
        {banner?.subtitle ? <Text style={[text.body, styles.lead]}>{banner.subtitle}</Text> : null}
        {banner?.image ? <FadeImage source={{ uri: banner.image }} style={styles.heroImage} resizeMode="contain" /> : null}
      </View>

      {config.data?.banner ? <Text style={styles.notice}>{config.data.banner}</Text> : null}

      {home.isLoading ? <Loading text={dict.app.loading} /> : null}

      {home.data ? (
        <View style={styles.content}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}>
            {home.data.categories.map(category => (
              <Pressable
                key={category.slug}
                accessibilityRole="link"
                onPress={() => navigation.navigate('Category', { category: category.slug, title: category.name })}
                style={styles.chip}
              >
                <Text style={styles.chipText}>{category.name}</Text>
              </Pressable>
            ))}
          </ScrollView>

          {[{ name: dict.home.newArrivals, products: home.data.new_arrivals }, ...home.data.collections].map(section => (
            <View key={section.name} style={styles.section}>
              <Text style={text.section}>{section.name}</Text>
              <View style={styles.grid}>
                {section.products.slice(0, 4).map(product => (
                  <ProductCard key={product.slug} product={product} width={card} />
                ))}
              </View>
            </View>
          ))}

          <Pressable accessibilityRole="link" onPress={() => Linking.openURL(`tel:${config.data?.support_phone ?? '+998509008858'}`)} style={styles.phone}>
            <Text style={styles.muted}>{dict.topBar.hours}</Text>
            <Text style={styles.phoneNumber}>{formatPhone(config.data?.support_phone ?? '+998509008858')}</Text>
          </Pressable>
        </View>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  hero: { backgroundColor: colors.sand, paddingHorizontal: space[4], paddingBottom: space[6] },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: space[8] },
  logo: { fontSize: 22, fontWeight: '700', letterSpacing: 22 * 0.22, color: colors.ink },
  round: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  eyebrow: { marginBottom: space[3] },
  lead: { marginTop: space[3], color: colors.graphite },
  heroImage: { height: 260, marginTop: space[4] },
  notice: { margin: space[4], padding: space[3], backgroundColor: colors.sandLight, color: colors.ink },
  content: { paddingTop: space[4] },
  chips: { paddingHorizontal: space[4], gap: space[2] },
  chip: { borderWidth: 1, borderColor: colors.lineStrong, borderRadius: 999, paddingHorizontal: space[4], minHeight: 40, justifyContent: 'center' },
  chipText: { fontSize: 14, color: colors.ink },
  section: { paddingHorizontal: space[4], marginTop: space[8], gap: space[4] },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: space[3], rowGap: space[6] },
  phone: { margin: space[4], marginTop: space[10], paddingVertical: space[3], borderTopWidth: 1, borderColor: colors.line },
  muted: { color: colors.graphite },
  phoneNumber: { fontSize: 17, fontWeight: '600', color: colors.ink, marginTop: 2 },
});
