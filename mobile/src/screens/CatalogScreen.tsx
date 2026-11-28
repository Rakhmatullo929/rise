import { useNavigation, useRoute, type RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { FlatList, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Glass } from '../components/Glass';
import { Header } from '../components/Header';
import { Icon } from '../components/Icon';
import { ProductCard } from '../components/ProductCard';
import { Button, Empty, Loading, styles as ui } from '../components/ui';
import { animateLayout } from '../motion';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space, text } from '../theme';

type Sort = 'new' | 'price_asc' | 'price_desc' | 'popular';
type Filters = { size?: string; color?: string; in_stock?: boolean; sort?: Sort; tryon?: boolean };
const PAGE = 24;

/** Каталог, категория и поиск: одна лента с фильтрами. Ячейки фиксированной высоты — прокрутка без пустот. */
export function CatalogScreen({ mode = 'catalog' }: { mode?: 'catalog' | 'search' }) {
  const route = useRoute<RouteProp<RootStack, 'Category'>>();
  const navigation = useNavigation<NativeStackNavigationProp<RootStack>>();
  const { api, locale, dict } = useSession();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const card = (width - space[4] * 2 - space[3]) / 2;
  const category = route.params?.category;
  const [q, setQ] = useState('');
  const [filters, setFilters] = useState<Filters>({});
  const [draft, setDraft] = useState<Filters>({});
  const [open, setOpen] = useState(false);

  const query = { category, q: mode === 'search' ? q.trim() || undefined : undefined, ...filters };
  const enabled = mode !== 'search' || q.trim().length >= 2;

  const categories = useQuery({
    queryKey: ['categories', locale],
    queryFn: async () => (await api.GET('/api/v1/catalog/categories')).data ?? [],
    enabled: mode === 'catalog' && !category,
  });
  const facets = useQuery({
    queryKey: ['facets', locale, query],
    queryFn: async () => (await api.GET('/api/v1/catalog/filters', { params: { query } })).data ?? null,
    enabled,
  });
  const products = useInfiniteQuery({
    queryKey: ['products', locale, query],
    initialPageParam: 1,
    queryFn: async ({ pageParam }) =>
      (await api.GET('/api/v1/catalog/products', { params: { query: { ...query, page: pageParam, page_size: PAGE } } })).data ?? null,
    getNextPageParam: (last, pages) => (last?.next ? pages.length + 1 : undefined),
    enabled,
  });
  const items = products.data?.pages.flatMap(page => page?.results ?? []) ?? [];
  const sorts: [Sort, string][] = [
    ['new', dict.catalog.sortNew],
    ['popular', dict.catalog.sortPopular],
    ['price_asc', dict.catalog.sortPriceAsc],
    ['price_desc', dict.catalog.sortPriceDesc],
  ];
  const active = Object.values(filters).filter(Boolean).length;

  const head = (
    <View style={styles.head}>
      {mode === 'search' ? (
        <TextInput
          autoFocus
          value={q}
          onChangeText={setQ}
          placeholder={dict.search.placeholder}
          placeholderTextColor={colors.muted}
          returnKeyType="search"
          accessibilityLabel={dict.search.placeholder}
          style={ui.input}
        />
      ) : !category ? (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips}>
          {(categories.data ?? []).flatMap(item => [item, ...item.children]).map(item => (
            <Pressable
              key={item.slug}
              accessibilityRole="link"
              onPress={() => navigation.navigate('Category', { category: item.slug, title: item.name })}
              style={styles.chip}
            >
              <Text style={styles.chipText}>{item.name}</Text>
            </Pressable>
          ))}
        </ScrollView>
      ) : null}
      <View style={styles.bar}>
        <Text style={styles.count}>{facets.data ? `${facets.data.count}` : ''}</Text>
        <Pressable
          accessibilityRole="button"
          onPress={() => {
            setDraft(filters);
            setOpen(true);
          }}
          style={styles.filterButton}
        >
          <Icon name="filter" size={20} />
          <Text style={styles.chipText}>
            {dict.app.filters}
            {active ? ` · ${active}` : ''}
          </Text>
        </Pressable>
      </View>
    </View>
  );

  return (
    <View style={styles.screen}>
      {mode === 'catalog' && !category ? (
        <View style={{ paddingTop: insets.top + space[3], paddingHorizontal: space[4] }}>
          <Text style={text.display} accessibilityRole="header">
            {dict.catalog.title}
          </Text>
        </View>
      ) : (
        <Header title={mode === 'search' ? dict.search.title : route.params?.title ?? dict.catalog.title} />
      )}
      <FlatList
        data={enabled ? items : []}
        keyExtractor={item => item.slug}
        numColumns={2}
        columnWrapperStyle={styles.row}
        renderItem={({ item }) => <ProductCard product={item} width={card} />}
        ListHeaderComponent={head}
        ListEmptyComponent={
          !enabled ? undefined : products.isLoading ? <Loading text={dict.app.loading} /> : <Empty text={dict.catalog.empty} />
        }
        ListFooterComponent={products.isFetchingNextPage ? <Loading /> : undefined}
        onEndReached={() => products.hasNextPage && !products.isFetchingNextPage && void products.fetchNextPage()}
        onEndReachedThreshold={0.6}
        initialNumToRender={6}
        windowSize={11}
        removeClippedSubviews
        contentContainerStyle={{ paddingBottom: insets.bottom + 120 }}
      />

      <Modal visible={open} animationType="slide" transparent onRequestClose={() => setOpen(false)}>
        <Pressable style={styles.backdrop} onPress={() => setOpen(false)} accessibilityLabel={dict.app.close} />
        <Glass style={[styles.sheet, { paddingBottom: insets.bottom + space[4] }]}>
          <Text style={text.section}>{dict.app.filters}</Text>
          <ScrollView contentContainerStyle={styles.sheetBody}>
            <Text style={ui.label}>{dict.catalog.sort}</Text>
            <View style={styles.wrap}>
              {sorts.map(([value, label]) => (
                <Option key={value} label={label} active={draft.sort === value} onPress={() => setDraft({ ...draft, sort: value })} />
              ))}
            </View>
            {facets.data?.sizes.length ? <Text style={ui.label}>{dict.catalog.size}</Text> : null}
            <View style={styles.wrap}>
              {facets.data?.sizes.map(size => (
                <Option key={size} label={size} active={draft.size === size} onPress={() => setDraft({ ...draft, size: draft.size === size ? undefined : size })} />
              ))}
            </View>
            {facets.data?.colors.length ? <Text style={ui.label}>{dict.catalog.color}</Text> : null}
            <View style={styles.wrap}>
              {facets.data?.colors.map(color => (
                <Option
                  key={color.slug}
                  label={color.name}
                  swatch={color.hex}
                  active={draft.color === color.slug}
                  onPress={() => setDraft({ ...draft, color: draft.color === color.slug ? undefined : color.slug })}
                />
              ))}
            </View>
            <Toggle label={dict.catalog.inStock} value={!!draft.in_stock} onChange={value => setDraft({ ...draft, in_stock: value || undefined })} />
            <Toggle label={dict.tryon.cta} value={!!draft.tryon} onChange={value => setDraft({ ...draft, tryon: value || undefined })} />
          </ScrollView>
          <View style={styles.sheetActions}>
            <Button kind="secondary" title={dict.app.reset} onPress={() => setDraft({})} style={styles.flex} />
            <Button
              title={dict.app.apply}
              onPress={() => {
                animateLayout();
                setFilters(draft);
                setOpen(false);
              }}
              style={styles.flex}
            />
          </View>
        </Glass>
      </Modal>
    </View>
  );
}

function Option({ label, active, onPress, swatch }: { label: string; active: boolean; onPress: () => void; swatch?: string }) {
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityState={{ selected: active }}
      onPress={() => {
        animateLayout();
        onPress();
      }}
      style={[styles.option, active && styles.optionActive]}
    >
      {swatch ? <View style={[styles.swatch, { backgroundColor: swatch }]} /> : null}
      <Text style={[styles.chipText, active && { color: colors.white }]}>{label}</Text>
    </Pressable>
  );
}

function Toggle({ label, value, onChange }: { label: string; value: boolean; onChange: (value: boolean) => void }) {
  return (
    <View style={styles.toggle}>
      <Text style={styles.chipText}>{label}</Text>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: colors.ink }} accessibilityLabel={label} />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  head: { paddingHorizontal: space[4], paddingTop: space[3], gap: space[3], marginBottom: space[3] },
  chips: { gap: space[2] },
  chip: { borderWidth: 1, borderColor: colors.lineStrong, borderRadius: 999, paddingHorizontal: space[4], minHeight: 40, justifyContent: 'center' },
  chipText: { fontSize: 14, color: colors.ink },
  bar: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  count: { color: colors.graphite },
  filterButton: { flexDirection: 'row', alignItems: 'center', gap: space[2], minHeight: 44 },
  row: { paddingHorizontal: space[4], gap: space[3], marginBottom: space[6] },
  backdrop: { flex: 1, backgroundColor: 'rgba(18,17,16,0.35)' },
  sheet: { maxHeight: '80%', borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: space[4], gap: space[3] },
  sheetBody: { gap: space[3], paddingBottom: space[4] },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space[2] },
  option: { flexDirection: 'row', alignItems: 'center', gap: space[2], minHeight: 40, paddingHorizontal: space[3], borderRadius: 999, borderWidth: 1, borderColor: colors.lineStrong, backgroundColor: colors.white },
  optionActive: { backgroundColor: colors.ink, borderColor: colors.ink },
  swatch: { width: 16, height: 16, borderRadius: 8, borderWidth: StyleSheet.hairlineWidth, borderColor: colors.lineStrong },
  toggle: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', minHeight: 44 },
  sheetActions: { flexDirection: 'row', gap: space[3] },
  flex: { flex: 1 },
});
