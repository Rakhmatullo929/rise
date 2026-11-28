import { isLiquidGlassSupported, LiquidGlassView } from '@callstack/liquid-glass';
import type { ReactNode } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { glass } from '../theme';

type Tone = 'light' | 'dark' | 'kraft';

const FALLBACK: Record<Tone, { backgroundColor: string; borderColor: string }> = {
  // Без преломления подложка плотнее, чтобы подписи читались над любым фото (контраст ≥ 4,5 : 1).
  light: { backgroundColor: 'rgba(255,255,255,0.94)', borderColor: glass.lightPanel.border },
  dark: { backgroundColor: 'rgba(28,26,24,0.94)', borderColor: glass.dark.border },
  kraft: { backgroundColor: 'rgba(196,168,130,0.97)', borderColor: glass.kraft.border },
};

const TINT: Record<Tone, string | undefined> = {
  light: undefined,
  dark: 'rgba(28,26,24,0.82)',
  kraft: 'rgba(196,168,130,0.75)',
};

/**
 * Liquid Glass для плавающего слоя (docs/DESIGN.md, раздел 7): на iOS 26+ — системный материал,
 * на Android и старых iOS — полупрозрачная подложка без преломления.
 */
export function Glass({
  tone = 'light',
  interactive,
  style,
  children,
}: {
  tone?: Tone;
  interactive?: boolean;
  style?: StyleProp<ViewStyle>;
  children?: ReactNode;
}) {
  if (isLiquidGlassSupported) {
    return (
      <LiquidGlassView style={style} effect="regular" tintColor={TINT[tone]} interactive={interactive}>
        {children}
      </LiquidGlassView>
    );
  }
  return <View style={[styles.fallback, FALLBACK[tone], style]}>{children}</View>;
}

export const glassSupported = isLiquidGlassSupported;

const styles = StyleSheet.create({
  fallback: { borderWidth: StyleSheet.hairlineWidth },
});
