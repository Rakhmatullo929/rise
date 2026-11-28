import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';

import { formatPrice, type Locale } from '@rise/shared';

import { colors, minTouchTarget, radius, space } from '../theme';

export function Button({
  title,
  onPress,
  kind = 'primary',
  disabled,
  busy,
  style,
}: {
  title: string;
  onPress: () => void;
  kind?: 'primary' | 'secondary' | 'kraft' | 'ghost' | 'light' | 'outlineLight';
  disabled?: boolean;
  busy?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const palette = {
    primary: { bg: colors.ink, fg: colors.white, border: colors.ink },
    secondary: { bg: colors.white, fg: colors.ink, border: colors.ink },
    kraft: { bg: colors.kraft, fg: colors.ink, border: colors.kraft },
    ghost: { bg: 'transparent', fg: colors.ink, border: 'transparent' },
    light: { bg: colors.white, fg: colors.ink, border: colors.white },
    outlineLight: { bg: 'transparent', fg: colors.white, border: 'rgba(255,255,255,0.5)' },
  }[kind];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: disabled || busy, busy }}
      disabled={disabled || busy}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        { backgroundColor: palette.bg, borderColor: palette.border, opacity: disabled ? 0.45 : pressed ? 0.8 : 1 },
        style,
      ]}
    >
      {busy ? (
        <ActivityIndicator color={palette.fg} />
      ) : (
        <Text style={[styles.buttonText, { color: palette.fg }]}>{title}</Text>
      )}
    </Pressable>
  );
}

export function Price({ value, old, locale, size = 15 }: { value: number; old?: number | null; locale: Locale; size?: number }) {
  if (old && old > value) {
    return (
      <Text style={{ fontSize: size }}>
        <Text style={{ color: colors.brick, fontWeight: '600' }}>{formatPrice(value, locale)}</Text>
        {'  '}
        <Text style={{ color: colors.muted, textDecorationLine: 'line-through' }}>{formatPrice(old, locale)}</Text>
      </Text>
    );
  }
  return <Text style={{ fontSize: size, color: colors.ink }}>{formatPrice(value, locale)}</Text>;
}

export function Empty({ text, children }: { text: string; children?: ReactNode }) {
  return (
    <View style={styles.empty}>
      <Text style={styles.emptyText}>{text}</Text>
      {children}
    </View>
  );
}

export function Loading({ text }: { text?: string }) {
  return (
    <View style={styles.empty}>
      <ActivityIndicator color={colors.ink} />
      {text ? <Text style={styles.muted}>{text}</Text> : null}
    </View>
  );
}

export function Title({ children }: { children: ReactNode }) {
  return (
    <Text accessibilityRole="header" style={styles.title}>
      {children}
    </Text>
  );
}

export const styles = StyleSheet.create({
  button: {
    minHeight: 52,
    borderRadius: radius.sm,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: space[6],
  },
  buttonText: { fontSize: 16, fontWeight: '600' },
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: space[8], gap: space[4] },
  emptyText: { fontSize: 16, color: colors.ink, textAlign: 'center' },
  muted: { color: colors.graphite },
  title: { fontSize: 26, fontWeight: '600', letterSpacing: -0.6, color: colors.ink },
  input: {
    minHeight: minTouchTarget + 4,
    borderWidth: 1,
    borderColor: colors.lineStrong,
    borderRadius: radius.sm,
    paddingHorizontal: space[3],
    fontSize: 16,
    color: colors.ink,
    backgroundColor: colors.white,
  },
  label: { fontSize: 13, color: colors.graphite, marginBottom: space[1] },
  error: { fontSize: 13, color: colors.brick },
});
