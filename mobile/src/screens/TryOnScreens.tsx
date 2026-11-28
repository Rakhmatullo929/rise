import { useRoute, type RouteProp } from '@react-navigation/native';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Alert, Animated, FlatList, Image, Linking, PanResponder, Pressable, ScrollView, Share, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { launchCamera, launchImageLibrary, type ImagePickerResponse } from 'react-native-image-picker';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { Schemas } from '@rise/api-client';
import { formatPrice } from '@rise/shared';

import { track } from '../analytics';
import { absolute, errorText } from '../api';
import { Glass } from '../components/Glass';
import { Header } from '../components/Header';
import { Button, Empty } from '../components/ui';
import { animateLayout, FadeImage, RiseIn, useReducedMotion } from '../motion';
import type { RootStack } from '../navigation/types';
import { useSession } from '../session';
import { colors, space } from '../theme';

type Job = Schemas['Job'];
type Photo = Schemas['Photo'];
const PICK = { mediaType: 'photo', maxWidth: 1536, maxHeight: 1536, quality: 0.9, includeBase64: false } as const;

/** «До / после»: шторка, которую тянут пальцем. */
function Compare({ before, after, labels }: { before: string; after: string; labels: { before: string; after: string; compare: string } }) {
  const [width, setWidth] = useState(1);
  const [split, setSplit] = useState(0.5);
  const widthRef = useRef(1);
  const responder = useRef(
    PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderGrant: event => setSplit(Math.min(1, Math.max(0, event.nativeEvent.locationX / widthRef.current))),
      onPanResponderMove: event => setSplit(Math.min(1, Math.max(0, event.nativeEvent.locationX / widthRef.current))),
    }),
  ).current;
  return (
    <View
      style={styles.stage}
      onLayout={event => {
        widthRef.current = event.nativeEvent.layout.width;
        setWidth(event.nativeEvent.layout.width);
      }}
      accessible
      accessibilityRole="adjustable"
      accessibilityLabel={labels.compare}
      accessibilityValue={{ min: 0, max: 100, now: Math.round(split * 100) }}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={event => setSplit(value => Math.min(1, Math.max(0, value + (event.nativeEvent.actionName === 'increment' ? 0.1 : -0.1))))}
      {...responder.panHandlers}
    >
      <FadeImage source={{ uri: after }} style={StyleSheet.absoluteFill} resizeMode="contain" />
      <View style={[styles.clip, { width: width * split }]}>
        <Image source={{ uri: before }} style={{ width, height: '100%' }} resizeMode="contain" />
      </View>
      <View style={[styles.divider, { left: width * split - 1 }]} />
      <Glass tone="dark" style={[styles.tag, styles.tagLeft]}>
        <Text style={styles.tagText}>{labels.before}</Text>
      </Glass>
      <Glass tone="dark" style={[styles.tag, styles.tagRight]}>
        <Text style={styles.tagText}>{labels.after}</Text>
      </Glass>
    </View>
  );
}

/** Полоса ожидания: быстро набирает первые проценты, потом замедляется и не доходит до конца, пока нет ответа. */
function Progress({ started }: { started: number }) {
  const reduced = useReducedMotion();
  const value = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    value.setValue(0.06);
    if (reduced) {
      value.setValue(0.5);
      return;
    }
    Animated.timing(value, { toValue: 0.92, duration: 25_000, easing: t => 1 - Math.pow(1 - t, 3), useNativeDriver: false }).start();
  }, [started, reduced, value]);
  const width = value.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] });
  return (
    <View style={styles.track}>
      <Animated.View style={[styles.bar, { width }]} />
    </View>
  );
}

export function TryOnScreen() {
  const { params } = useRoute<RouteProp<RootStack, 'TryOn'>>();
  const { api, dict, locale, setCartCount, user } = useSession();
  const insets = useSafeAreaInsets();
  const t = dict.tryon;
  const [photo, setPhoto] = useState<Photo | null>(null);
  const [colorSlug, setColorSlug] = useState(params?.color);
  const [size, setSize] = useState<string | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [started, setStarted] = useState(0);
  const [tick, setTick] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const product = useQuery({
    queryKey: ['product', locale, params?.slug],
    queryFn: async () => (await api.GET('/api/v1/catalog/products/{slug}', { params: { path: { slug: params?.slug ?? '' } } })).data ?? null,
    enabled: !!params?.slug,
  });
  const photos = useQuery({ queryKey: ['tryon-photos', user?.id], queryFn: async () => (await api.GET('/api/v1/tryon/photos')).data ?? [] });
  const quota = useQuery({ queryKey: ['tryon-quota', user?.id], queryFn: async () => (await api.GET('/api/v1/tryon/quota')).data ?? null });

  useEffect(() => {
    if (!photo && photos.data?.length) {
      setPhoto(photos.data[0]);
    }
  }, [photo, photos.data]);

  const running = job?.status === 'queued' || job?.status === 'running';
  useEffect(() => {
    if (!running || !job) {
      return;
    }
    const timer = setTimeout(async () => {
      setTick(Date.now());
      const { data } = await api.GET('/api/v1/tryon/jobs/{id}', { params: { path: { id: job.id } } });
      if (data) {
        if (data.status !== job.status) {
          animateLayout();
        }
        setJob(data);
        if (data.status !== 'queued' && data.status !== 'running') {
          void quota.refetch();
        }
      }
    }, 2000);
    return () => clearTimeout(timer);
  }, [api, job, running, quota]);

  const p = product.data;
  const colors_ = p?.colors.filter(c => c.tryon_available) ?? [];
  const color = colors_.find(c => c.slug === colorSlug) ?? colors_[0];
  const variants = p?.variants.filter(v => v.color === color?.slug) ?? [];
  const sized = variants.find(v => v.size === size);
  const tryVariant = sized ?? variants.find(v => v.stock_level !== 'out') ?? variants[0];

  const upload = async (result: ImagePickerResponse) => {
    animateLayout();
    if (result.didCancel) {
      return;
    }
    if (result.errorCode) {
      if (result.errorCode === 'permission' || result.errorCode === 'camera_unavailable') {
        Alert.alert(t.title, dict.app.cameraDenied, [
          { text: dict.app.close, style: 'cancel' },
          { text: dict.app.openSettings, onPress: () => void Linking.openSettings() },
        ]);
      } else {
        setError(result.errorMessage ?? dict.errors.unknown);
      }
      return;
    }
    const asset = result.assets?.[0];
    if (!asset?.uri) {
      return;
    }
    setUploading(true);
    setError('');
    const form = new FormData();
    form.append('image', { uri: asset.uri, type: asset.type ?? 'image/jpeg', name: asset.fileName ?? 'photo.jpg' } as unknown as Blob);
    form.append('consent', 'true');
    const { data, error: apiError } = await api.POST('/api/v1/tryon/photos', {
      body: form as unknown as Schemas['PhotoUploadRequest'],
      bodySerializer: body => body as unknown as FormData,
    });
    setUploading(false);
    if (data) {
      setPhoto(data);
      setJob(null);
      void photos.refetch();
    } else {
      setError(errorText(apiError, dict.errors));
    }
  };

  const choose = (source: 'camera' | 'library') =>
    Alert.alert(t.title, t.consent, [
      { text: dict.app.close, style: 'cancel' },
      {
        text: source === 'camera' ? dict.app.takePhoto : dict.app.pickPhoto,
        onPress: () =>
          void (source === 'camera' ? launchCamera({ ...PICK, cameraType: 'back', saveToPhotos: false }) : launchImageLibrary({ ...PICK, selectionLimit: 1 })).then(upload),
      },
    ]);

  const start = async (variantId = tryVariant?.id) => {
    if (!photo || !variantId) {
      setError(dict.app.choosePhotoFirst);
      return;
    }
    setError('');
    setNotice('');
    setStarted(Date.now());
    const { data, error: apiError } = await api.POST('/api/v1/tryon/jobs', { body: { photo_id: photo.id, variant_id: variantId } });
    if (data) {
      setJob(data);
    } else {
      setError(errorText(apiError, dict.errors));
    }
  };

  const cancel = async () => {
    if (job) {
      await api.DELETE('/api/v1/tryon/jobs/{id}', { params: { path: { id: job.id } } });
      setJob(null);
    }
  };

  const addToCart = async () => {
    if (!sized && p?.sizes.length) {
      setNotice(dict.product.chooseSize);
      return;
    }
    const variant = sized ?? variants[0];
    const { data, error: apiError } = await api.POST('/api/v1/cart/items', { body: { variant_id: variant.id, quantity: 1 } });
    if (data) {
      setCartCount(data.count);
      setNotice(dict.cart.added);
      track('add_to_cart', { product_slug: p?.slug, value: variant.price });
    } else {
      setNotice(errorText(apiError, dict.errors));
    }
  };

  const elapsed = (tick - started) / 1000;
  const stage = elapsed < 3 ? t.stageQueued : elapsed < 10 ? t.stageFit : elapsed < 20 ? t.stageDetails : t.stageAlmost;
  const q = quota.data;

  return (
    <View style={styles.dark}>
      <Header title={t.title} dark />
      <ScrollView contentContainerStyle={[styles.body, { paddingBottom: insets.bottom + 260 }]}>
        {job?.status === 'done' && job.result_url ? (
          <Compare before={absolute(job.photo_url)!} after={absolute(job.result_url)!} labels={t} />
        ) : running ? (
          <View style={styles.stage}>
            {photo ? <Image source={{ uri: absolute(photo.url) }} style={[StyleSheet.absoluteFill, styles.dim]} resizeMode="contain" /> : null}
            <View style={styles.progress}>
              <Progress started={started} />
              <RiseIn key={stage}>
                <Text style={styles.stageText} accessibilityLiveRegion="polite">
                  {stage}
                </Text>
              </RiseIn>
              <Button kind="outlineLight" title={t.cancel} onPress={() => void cancel()} />
            </View>
          </View>
        ) : photo ? (
          <View style={styles.stage}>
            <FadeImage source={{ uri: absolute(photo.url) }} style={StyleSheet.absoluteFill} resizeMode="contain" accessibilityLabel={t.yourPhotos} />
          </View>
        ) : (
          <View style={styles.intro}>
            <Text style={styles.white}>{t.intro}</Text>
            <Text style={styles.subtitle}>{t.tipsTitle}</Text>
            {t.tips.map(tip => (
              <Text key={tip} style={styles.tip}>
                • {tip}
              </Text>
            ))}
          </View>
        )}
        {job?.status === 'failed' ? <Text style={styles.error}>{t.failed}</Text> : null}
        {error ? (
          <Text accessibilityRole="alert" style={styles.error}>
            {error}
          </Text>
        ) : null}

        <View style={styles.row}>
          <Button kind="light" title={dict.app.takePhoto} onPress={() => choose('camera')} busy={uploading} style={styles.flex} />
          <Button kind="outlineLight" title={dict.app.pickPhoto} onPress={() => choose('library')} disabled={uploading} style={styles.flex} />
        </View>
        {(photos.data ?? []).length > 1 ? (
          <FlatList
            horizontal
            data={photos.data}
            keyExtractor={item => item.id}
            contentContainerStyle={styles.thumbs}
            renderItem={({ item }) => (
              <Pressable accessibilityRole="button" accessibilityState={{ selected: photo?.id === item.id }} onPress={() => { setPhoto(item); setJob(null); }}>
                <Image source={{ uri: absolute(item.url) }} style={[styles.thumb, photo?.id === item.id && styles.thumbActive]} />
              </Pressable>
            )}
          />
        ) : null}
        {q ? <Text style={styles.muted}>{(q.period === 'day' ? t.leftToday : t.left).replace('{left}', String(q.left)).replace('{limit}', String(q.limit))}</Text> : null}
        {!p ? <Text style={styles.muted}>{t.chooseItem}</Text> : null}
      </ScrollView>

      {p ? (
        <Glass tone="dark" style={[styles.sheet, { paddingBottom: insets.bottom + space[3] }]}>
          <View style={styles.between}>
            <Text style={styles.white} numberOfLines={1}>
              {p.name}
            </Text>
            <Text style={styles.white}>{formatPrice(tryVariant?.price ?? p.price, locale)}</Text>
          </View>
          {colors_.length > 1 ? (
            <View style={styles.row}>
              {colors_.map(c => (
                <Pressable
                  key={c.slug}
                  accessibilityRole="radio"
                  accessibilityLabel={c.name}
                  accessibilityState={{ selected: c.slug === color?.slug }}
                  onPress={() => {
                    setColorSlug(c.slug);
                    if (job?.status === 'done' || job?.status === 'failed') {
                      const next = p.variants.find(v => v.color === c.slug);
                      void start(next?.id);
                    }
                  }}
                  style={[styles.swatch, { backgroundColor: c.hex }, c.slug === color?.slug && styles.swatchActive]}
                />
              ))}
            </View>
          ) : null}
          {p.sizes.length ? (
            <View style={styles.row}>
              {p.sizes.map(value => {
                const out = !variants.find(v => v.size === value && v.stock_level !== 'out');
                return (
                  <Pressable key={value} accessibilityRole="radio" accessibilityState={{ selected: size === value, disabled: out }} disabled={out} onPress={() => setSize(value)} style={[styles.size, size === value && styles.sizeActive, out && styles.out]}>
                    <Text style={[styles.white, size === value && { color: colors.ink }]}>{value}</Text>
                  </Pressable>
                );
              })}
            </View>
          ) : null}
          {notice ? (
            <RiseIn key={notice}>
              <Text style={styles.white}>{notice}</Text>
            </RiseIn>
          ) : null}
          <View style={styles.row}>
            <Button kind="kraft" title={t.start} onPress={() => void start()} disabled={!photo || running || q?.available === false} style={styles.flex} />
            <Button kind="light" title={dict.product.addToCart} onPress={() => void addToCart()} style={styles.flex} />
          </View>
        </Glass>
      ) : null}
    </View>
  );
}

export function LooksScreen() {
  const { api, dict, user } = useSession();
  const { width } = useWindowDimensions();
  const t = dict.tryon;
  const looks = useQuery({ queryKey: ['looks', user?.id], queryFn: async () => (await api.GET('/api/v1/tryon/looks')).data ?? [] });
  const size = (width - space[4] * 2 - space[3]) / 2;
  const remove = async (id: string) => {
    await api.DELETE('/api/v1/tryon/looks/{id}', { params: { path: { id } } });
    void looks.refetch();
  };
  return (
    <View style={styles.dark}>
      <Header title={t.looks} dark />
      <FlatList
        data={looks.data ?? []}
        keyExtractor={item => item.id}
        numColumns={2}
        columnWrapperStyle={styles.grid}
        ListEmptyComponent={<Empty text={t.noLooks} />}
        renderItem={({ item }) => (
          <View style={{ width: size, gap: space[1] }}>
            <FadeImage source={{ uri: absolute(item.result_url) }} style={{ width: size, height: size * 1.33, backgroundColor: colors.inkSurface }} resizeMode="cover" accessibilityLabel={item.product?.name} />
            <Text style={styles.muted} numberOfLines={1}>
              {item.product ? `${item.product.name} · ${item.product.color_name}` : ''}
            </Text>
            <View style={styles.row}>
              <Pressable accessibilityRole="button" onPress={() => void Share.share({ url: absolute(item.result_url) ?? '', message: item.product?.name ?? 'Rise' })}>
                <Text style={styles.link}>{t.share}</Text>
              </Pressable>
              <Pressable accessibilityRole="button" onPress={() => void remove(item.id)}>
                <Text style={styles.link}>{t.delete}</Text>
              </Pressable>
            </View>
          </View>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  dark: { flex: 1, backgroundColor: colors.ink },
  body: { padding: space[4], gap: space[4] },
  stage: { aspectRatio: 3 / 4, width: '100%', backgroundColor: colors.inkSurface, overflow: 'hidden', borderRadius: 2 },
  clip: { position: 'absolute', top: 0, bottom: 0, left: 0, overflow: 'hidden' },
  divider: { position: 'absolute', top: 0, bottom: 0, width: 2, backgroundColor: colors.white },
  tag: { position: 'absolute', top: space[3], borderRadius: 999, paddingHorizontal: space[3], paddingVertical: 4 },
  tagLeft: { left: space[3] },
  tagRight: { right: space[3] },
  tagText: { color: colors.white, fontSize: 12 },
  dim: { opacity: 0.4 },
  progress: { position: 'absolute', left: 0, right: 0, bottom: space[6], alignItems: 'center', gap: space[2] },
  stageText: { color: colors.white, fontSize: 18 },
  track: { height: 3, alignSelf: 'stretch', marginHorizontal: space[8], borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.15)', overflow: 'hidden' },
  bar: { height: 3, backgroundColor: colors.kraft },
  intro: { backgroundColor: colors.inkSurface, padding: space[6], gap: space[2] },
  white: { color: colors.white, fontSize: 15, flexShrink: 1 },
  subtitle: { color: colors.white, fontWeight: '600', marginTop: space[3] },
  tip: { color: colors.onInkMuted },
  muted: { color: colors.onInkMuted, fontSize: 13 },
  error: { color: colors.kraft },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: space[2], alignItems: 'center' },
  between: { flexDirection: 'row', justifyContent: 'space-between', gap: space[3] },
  flex: { flex: 1 },
  thumbs: { gap: space[2] },
  thumb: { width: 54, height: 72, borderRadius: 2, borderWidth: 2, borderColor: 'transparent' },
  thumbActive: { borderColor: colors.kraft },
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: space[4], gap: space[3] },
  swatch: { width: 34, height: 34, borderRadius: 17, borderWidth: 2, borderColor: 'rgba(255,255,255,0.3)' },
  swatchActive: { borderColor: colors.kraft },
  size: { minWidth: 44, minHeight: 40, borderRadius: 2, borderWidth: 1, borderColor: 'rgba(255,255,255,0.35)', alignItems: 'center', justifyContent: 'center', paddingHorizontal: space[2] },
  sizeActive: { backgroundColor: colors.white, borderColor: colors.white },
  out: { opacity: 0.35 },
  grid: { paddingHorizontal: space[4], gap: space[3], marginBottom: space[6] },
  link: { color: colors.white, textDecorationLine: 'underline', fontSize: 13 },
});
