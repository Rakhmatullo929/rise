/**
 * Дизайн-токены Rise. Единственный источник цветов и размеров для сайта и приложения.
 * Правила применения — docs/DESIGN.md. После правки: `npm run tokens` (пересобирает theme.css).
 */

export const colors = {
  white: "#FFFFFF",
  ink: "#121110",
  inkSurface: "#1C1A18",
  sand: "#EFE9DF",
  sandLight: "#F7F4EF",
  beige: "#DDD0BC",
  kraft: "#C4A882",
  kraftDark: "#7A6142",
  graphite: "#5C5750",
  muted: "#7A746B",
  line: "#E6E1D9",
  lineStrong: "#D9D2C7",
  brick: "#B23A1E",
  onInkMuted: "#B8B2A8",
} as const;

/** Шаг 4 px. Ключ — множитель шага. */
export const space = {
  1: 4,
  2: 8,
  3: 12,
  4: 16,
  6: 24,
  8: 32,
  10: 40,
  14: 56,
  24: 96,
} as const;

export const radius = {
  /** Кнопки, поля, карточки */
  sm: 2,
  /** Фильтры-«таблетки», круглые кнопки, стекло в приложении */
  pill: 999,
} as const;

export const fontFamily = {
  sans: "Onest",
} as const;

export const fontWeight = {
  regular: "400",
  medium: "500",
  semibold: "600",
  bold: "700",
} as const;

export const typeScale = {
  displayWeb: { size: 76, lineHeight: 73, letterSpacing: -0.03, weight: "600", uppercase: true },
  displayApp: { size: 26, lineHeight: 26, letterSpacing: -0.03, weight: "600", uppercase: true },
  section: { size: 32, lineHeight: 36, letterSpacing: -0.02, weight: "600", uppercase: false },
  body: { size: 15, lineHeight: 22, letterSpacing: 0, weight: "400", uppercase: false },
  caption: { size: 12, lineHeight: 18, letterSpacing: 0.14, weight: "500", uppercase: true },
} as const;

/** Liquid Glass — только в приложении (docs/DESIGN.md, раздел 7). */
export const glass = {
  lightPanel: { background: "rgba(255,255,255,0.6)", blur: 22, border: "rgba(255,255,255,0.8)" },
  lightButton: { background: "rgba(255,255,255,0.55)", blur: 18, border: "rgba(255,255,255,0.8)" },
  onWhite: { background: "rgba(18,17,16,0.05)", blur: 18, border: "rgba(18,17,16,0.06)" },
  kraft: { background: "rgba(196,168,130,0.88)", blur: 22, border: "rgba(255,255,255,0.5)" },
  dark: { background: "rgba(28,26,24,0.6)", blur: 24, border: "rgba(255,255,255,0.18)" },
} as const;

export const minTouchTarget = 44;

export const tokens = {
  colors,
  space,
  radius,
  fontFamily,
  fontWeight,
  typeScale,
  glass,
  minTouchTarget,
} as const;

export type ColorName = keyof typeof colors;
