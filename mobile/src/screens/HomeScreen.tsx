import { Linking, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { formatPhone } from '@rise/shared';

import { HealthCard } from '../components/HealthCard';
import { STORE_PHONE } from '../config';
import { colors, minTouchTarget, space, text } from '../theme';

export function HomeScreen() {
  const insets = useSafeAreaInsets();

  return (
    <ScrollView style={styles.screen} contentContainerStyle={{ paddingBottom: insets.bottom + space[8] }}>
      <View style={[styles.hero, { paddingTop: insets.top + space[4] }]}>
        <Text style={styles.logo} accessibilityRole="header">
          RISE
        </Text>
        <Text style={[text.caption, styles.eyebrow]}>Новая коллекция</Text>
        <Text style={text.display}>Гардероб{'\n'}без лишнего</Text>
        <Text style={[text.body, styles.lead]}>
          Чистые силуэты, премиальные ткани, честные цены. Приложение скоро откроется.
        </Text>
      </View>

      <View style={styles.content}>
        <HealthCard />
        <Pressable
          accessibilityRole="link"
          onPress={() => Linking.openURL(`tel:${STORE_PHONE}`)}
          style={styles.phone}
        >
          <Text style={[text.body, styles.muted]}>Магазин в Бухаре</Text>
          <Text style={[text.body, styles.phoneNumber]}>{formatPhone(STORE_PHONE)}</Text>
        </Pressable>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  hero: {
    backgroundColor: colors.sand,
    paddingHorizontal: space[6] - space[1],
    paddingBottom: space[8],
  },
  logo: {
    fontSize: 22,
    fontWeight: '700',
    letterSpacing: 22 * 0.22,
    color: colors.ink,
    marginBottom: space[10],
  },
  eyebrow: { marginBottom: space[3] },
  lead: { marginTop: space[4], color: colors.graphite, maxWidth: 300 },
  content: { padding: space[4], gap: space[4] },
  phone: {
    minHeight: minTouchTarget,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  muted: { color: colors.graphite },
  phoneNumber: { fontWeight: '600' },
});
