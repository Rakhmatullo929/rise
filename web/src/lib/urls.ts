import type { Locale } from "@rise/shared";

export const productHref = (locale: Locale, slug: string, color?: string) =>
  `/${locale}/product/${slug}${color ? `?color=${encodeURIComponent(color)}` : ""}`;

export const catalogHref = (locale: Locale, category?: string) =>
  category ? `/${locale}/catalog/${category}` : `/${locale}/catalog`;

export const searchHref = (locale: Locale, q: string) => `/${locale}/search?q=${encodeURIComponent(q)}`;

export const pageHref = (locale: Locale, slug: string) => `/${locale}/pages/${slug}`;

/** Ссылка из админки вида «/catalog/clothing» превращается в адрес на текущем языке. */
export const localizeLink = (locale: Locale, link: string) =>
  link.startsWith("/") && !/^\/(ru|uz|en)(\/|$)/.test(link) ? `/${locale}${link}` : link;
