import { StyleSheet } from 'react-native';
import { colors, radius, space, typeScale } from '@rise/tokens';

export { colors, glass, minTouchTarget, radius, space } from '@rise/tokens';

/** Текстовые стили из шкалы docs/DESIGN.md. Onest подключим на этапе 6, пока системный шрифт. */
export const text = StyleSheet.create({
  display: {
    fontSize: typeScale.displayApp.size,
    lineHeight: typeScale.displayApp.lineHeight,
    letterSpacing: typeScale.displayApp.size * typeScale.displayApp.letterSpacing,
    fontWeight: typeScale.displayApp.weight,
    textTransform: 'uppercase',
    color: colors.ink,
  },
  section: {
    fontSize: 20,
    lineHeight: 26,
    fontWeight: '600',
    letterSpacing: -0.4,
    color: colors.ink,
  },
  body: {
    fontSize: typeScale.body.size,
    lineHeight: typeScale.body.lineHeight,
    color: colors.ink,
  },
  caption: {
    fontSize: 11,
    lineHeight: 16,
    fontWeight: '600',
    letterSpacing: 11 * 0.12,
    textTransform: 'uppercase',
    color: colors.kraftDark,
  },
});

export const surfaces = StyleSheet.create({
  card: {
    borderRadius: radius.sm,
    borderWidth: StyleSheet.hairlineWidth,
    borderColor: colors.line,
    padding: space[4],
    backgroundColor: colors.white,
  },
});
