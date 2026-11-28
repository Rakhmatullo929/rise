import { useNetInfo } from '@react-native-community/netinfo';
import { StyleSheet, Text } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useDict } from '../session';
import { colors, space } from '../theme';
import { Glass } from './Glass';

/** Без сети каталог виден из кеша, а сверху — понятная плашка. */
export function OfflineBanner() {
  const net = useNetInfo();
  const dict = useDict();
  const insets = useSafeAreaInsets();
  if (net.isConnected !== false) {
    return null;
  }
  return (
    <Glass tone="dark" style={[styles.banner, { top: insets.top + space[1] }]}>
      <Text accessibilityRole="alert" style={styles.text}>
        {dict.app.offline}
      </Text>
    </Glass>
  );
}

const styles = StyleSheet.create({
  banner: {
    position: 'absolute',
    left: space[4],
    right: space[4],
    borderRadius: 999,
    paddingVertical: space[2],
    paddingHorizontal: space[4],
    zIndex: 10,
  },
  text: { color: colors.white, fontSize: 13, textAlign: 'center' },
});
