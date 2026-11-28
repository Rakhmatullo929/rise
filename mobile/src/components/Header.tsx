import { useNavigation } from '@react-navigation/native';
import type { ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { PressableScale } from '../motion';
import { useDict } from '../session';
import { colors, space } from '../theme';
import { Glass } from './Glass';
import { Icon } from './Icon';

/** Шапка экрана: круглая стеклянная кнопка «назад» и заголовок. */
export function Header({ title, dark, right, modal }: { title?: string; dark?: boolean; right?: ReactNode; modal?: boolean }) {
  const navigation = useNavigation();
  const insets = useSafeAreaInsets();
  const dict = useDict();
  const fg = dark ? colors.white : colors.ink;
  return (
    <View style={[styles.header, { paddingTop: modal ? space[4] : insets.top + space[2] }]}>
      {navigation.canGoBack() ? (
        <PressableScale scaleTo={0.9} accessibilityRole="button" accessibilityLabel={dict.app.close} onPress={() => navigation.goBack()}>
          <Glass tone={dark ? 'dark' : 'light'} interactive style={styles.round}>
            <Icon name="back" color={fg} size={22} />
          </Glass>
        </PressableScale>
      ) : (
        <View style={styles.round} />
      )}
      {title ? (
        <Text numberOfLines={1} accessibilityRole="header" style={[styles.title, { color: fg }]}>
          {title}
        </Text>
      ) : (
        <View style={styles.flex} />
      )}
      <View style={styles.right}>{right}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: space[4], paddingBottom: space[2], gap: space[3] },
  round: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  title: { flex: 1, fontSize: 18, fontWeight: '600' },
  flex: { flex: 1 },
  right: { minWidth: 44, alignItems: 'flex-end' },
});
