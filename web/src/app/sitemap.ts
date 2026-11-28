import type { MetadataRoute } from "next";
import { connection } from "next/server";

import { LOCALES, type Locale } from "@rise/shared";

import { getSitemap } from "@/lib/data";
import { SITE_URL } from "@/lib/seo";
import { catalogHref, pageHref, productHref } from "@/lib/urls";

function entry(path: (locale: Locale) => string, lastModified?: string, priority = 0.5): MetadataRoute.Sitemap {
  const languages = Object.fromEntries(LOCALES.map((item) => [item, `${SITE_URL}${path(item)}`]));
  return LOCALES.map((locale) => ({
    url: `${SITE_URL}${path(locale)}`,
    lastModified,
    priority,
    alternates: { languages },
  }));
}

/** Карта сайта: главная, каталог, категории, товары и страницы на трёх языках со связью версий. */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  // Данные берутся с бэкенда во время запроса, а не при сборке.
  await connection();
  const data = await getSitemap();
  return [
    ...entry((locale) => `/${locale}`, undefined, 1),
    ...entry((locale) => catalogHref(locale), undefined, 0.9),
    ...data.categories.flatMap((item) => entry((locale) => catalogHref(locale, item.slug), item.updated_at, 0.8)),
    ...data.products.flatMap((item) => entry((locale) => productHref(locale, item.slug), item.updated_at, 0.7)),
    ...data.pages.flatMap((item) => entry((locale) => pageHref(locale, item.slug), item.updated_at, 0.3)),
  ];
}
