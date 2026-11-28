/**
 * Данные с бэкенда для серверных компонентов.
 *
 * Каждый запрос кешируется ("use cache") с тегами. Django сообщает об изменениях в админке
 * через /revalidate, и Next.js сбрасывает нужные теги. Без сигнала данные обновляются раз в минуту.
 * Вызывать только после доступа к данным запроса (params, searchParams или connection()):
 * так при сборке сайт не обращается к бэкенду.
 */
import { cacheLife, cacheTag } from "next/cache";

import type { Schemas } from "@rise/api-client";
import type { Locale } from "@rise/shared";

import { serverApi } from "@/lib/api";

const MINUTE = { stale: 60, revalidate: 60, expire: 3600 };

export type ProductQuery = {
  category?: string;
  size?: string;
  color?: string;
  price_min?: number;
  price_max?: number;
  in_stock?: boolean;
  q?: string;
  sort?: "new" | "price_asc" | "price_desc" | "popular";
  page?: number;
};

function unwrap<T>(result: { data?: T; error?: unknown; response: Response }, what: string): T {
  if (result.data === undefined) {
    throw new Error(`${what}: HTTP ${result.response.status}`);
  }
  return result.data;
}

export async function getCategories(locale: Locale): Promise<Schemas["Category"][]> {
  "use cache";
  cacheTag("categories");
  cacheLife(MINUTE);
  return unwrap(await serverApi(locale).GET("/api/v1/catalog/categories"), "categories");
}

export async function getHome(locale: Locale): Promise<Schemas["Home"]> {
  "use cache";
  cacheTag("home", "catalog");
  cacheLife(MINUTE);
  return unwrap(await serverApi(locale).GET("/api/v1/content/home"), "home");
}

export async function getProducts(locale: Locale, query: ProductQuery): Promise<Schemas["PaginatedProductCardList"]> {
  "use cache";
  cacheTag("catalog");
  cacheLife(MINUTE);
  return unwrap(await serverApi(locale).GET("/api/v1/catalog/products", { params: { query } }), "products");
}

export async function getFacets(locale: Locale, query: ProductQuery): Promise<Schemas["Facets"]> {
  "use cache";
  cacheTag("catalog");
  cacheLife(MINUTE);
  const { category, q } = query;
  return unwrap(await serverApi(locale).GET("/api/v1/catalog/filters", { params: { query: { category, q } } }), "facets");
}

/** null — товара нет или он снят с публикации. */
export async function getProduct(locale: Locale, slug: string): Promise<Schemas["ProductDetail"] | null> {
  "use cache";
  cacheTag(`product:${slug}`, "catalog");
  cacheLife(MINUTE);
  const result = await serverApi(locale).GET("/api/v1/catalog/products/{slug}", { params: { path: { slug } } });
  if (result.response.status === 404) {
    return null;
  }
  return unwrap(result, "product");
}

export async function getPage(locale: Locale, slug: string): Promise<Schemas["Page"] | null> {
  "use cache";
  cacheTag(`page:${slug}`);
  cacheLife(MINUTE);
  const result = await serverApi(locale).GET("/api/v1/content/pages/{slug}", { params: { path: { slug } } });
  if (result.response.status === 404) {
    return null;
  }
  return unwrap(result, "page");
}

export async function getSitemap(): Promise<Schemas["Sitemap"]> {
  "use cache";
  cacheTag("catalog", "pages", "categories");
  cacheLife({ stale: 3600, revalidate: 3600, expire: 86400 });
  return unwrap(await serverApi("ru").GET("/api/v1/catalog/sitemap"), "sitemap");
}
