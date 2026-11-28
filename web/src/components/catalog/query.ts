import type { ProductQuery } from "@/lib/data";

export type RawSearchParams = Record<string, string | string[] | undefined>;

const SORTS = ["new", "price_asc", "price_desc", "popular"] as const;

const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value) ?? "";

const positiveInt = (value: string) => {
  const number = Number.parseInt(value.replace(/\D/g, ""), 10);
  return Number.isFinite(number) && number >= 0 ? number : undefined;
};

/** Фильтры из адреса страницы: ?size=M,L&color=black&price_min=100000&in_stock=1&sort=price_asc&q=… */
export function parseQuery(raw: RawSearchParams): ProductQuery {
  const sort = first(raw.sort);
  return {
    size: first(raw.size) || undefined,
    color: first(raw.color) || undefined,
    price_min: positiveInt(first(raw.price_min)),
    price_max: positiveInt(first(raw.price_max)),
    in_stock: first(raw.in_stock) === "1" || undefined,
    sort: (SORTS as readonly string[]).includes(sort) ? (sort as ProductQuery["sort"]) : undefined,
    q: first(raw.q).trim().slice(0, 100) || undefined,
  };
}

/** Обратно в строку адреса — только заданные фильтры. */
export function toSearchString(query: ProductQuery): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === "" || key === "page" || key === "category") {
      continue;
    }
    params.set(key, value === true ? "1" : String(value));
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}
