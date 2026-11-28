import type { Locale } from "@rise/shared";

/** «1 товар», «3 товара», «24 товара», «5 товаров». forms: one, few, many (для uz и en — one и many). */
export function plural(locale: Locale, count: number, forms: { one: string; few?: string; many: string }) {
  const rule = new Intl.PluralRules(locale === "uz" ? "uz-Latn" : locale).select(count);
  const word = rule === "one" ? forms.one : rule === "few" ? (forms.few ?? forms.many) : forms.many;
  return `${count} ${word}`;
}
