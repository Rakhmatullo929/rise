import type { Locale } from "./locale.ts";

const NBSP = " ";
const CURRENCY: Record<Locale, string> = {
  ru: "сум",
  uz: "so‘m",
  en: "UZS",
};

/**
 * Цена в сумах: 1250000 → «1 250 000 сум» (ru), «1 250 000 so‘m» (uz), «1,250,000 UZS» (en).
 * Разделители — неразрывные пробелы, чтобы цена не переносилась.
 */
export function formatPrice(amount: number, locale: Locale = "ru"): string {
  if (!Number.isFinite(amount)) {
    throw new RangeError(`Цена должна быть числом, получено: ${amount}`);
  }
  const sign = amount < 0 ? "−" : "";
  const digits = Math.abs(Math.round(amount)).toString();
  const separator = locale === "en" ? "," : NBSP;
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, separator);
  return `${sign}${grouped}${NBSP}${CURRENCY[locale]}`;
}
