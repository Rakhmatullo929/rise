import { LOCALES, type Locale } from "@rise/shared";

/** Адрес сайта для канонических ссылок, карты сайта и Open Graph. На сервере — https://rise.luxury. */
export const SITE_URL = (process.env.SITE_URL ?? "http://localhost:3000").replace(/\/$/, "");

const OG_LOCALE: Record<Locale, string> = { ru: "ru_RU", uz: "uz_UZ", en: "en_US" };

/** Канонический адрес и связь языковых версий одной страницы. */
export function alternates(locale: Locale, path: (locale: Locale) => string) {
  return {
    canonical: path(locale),
    languages: { ...Object.fromEntries(LOCALES.map((item) => [item, path(item)])), "x-default": path("ru") },
  };
}

export function openGraph(locale: Locale, title: string, description: string, images: string[] = []) {
  return {
    type: "website" as const,
    siteName: "Rise",
    locale: OG_LOCALE[locale],
    title,
    description,
    images,
  };
}
