"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import type { Schemas } from "@rise/api-client";

import { toSearchString } from "@/components/catalog/query";
import type { ProductQuery } from "@/lib/data";

export type FilterLabels = {
  size: string;
  color: string;
  price: string;
  priceFrom: string;
  priceTo: string;
  apply: string;
  inStock: string;
  reset: string;
  sort: string;
  sortNew: string;
  sortPriceAsc: string;
  sortPriceDesc: string;
  sortPopular: string;
};

const list = (value?: string) => (value ? value.split(",").filter(Boolean) : []);

function toggle(values: string[], value: string) {
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
}

function Dropdown({ label, active, children }: { label: string; active: number; children: React.ReactNode }) {
  return (
    <details className="group relative">
      <summary className="flex h-11 cursor-pointer list-none items-center gap-1.5 text-sm font-medium [&::-webkit-details-marker]:hidden">
        {label}
        {active > 0 && (
          <span className="flex size-5 items-center justify-center rounded-full bg-ink text-[11px] text-white">{active}</span>
        )}
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true" className="transition-transform group-open:rotate-180">
          <path d="M6 9l6 6 6-6" />
        </svg>
      </summary>
      <div className="absolute top-12 left-0 z-20 w-72 border border-line bg-white p-4 shadow-[0_12px_32px_rgba(18,17,16,0.12)]">
        {children}
      </div>
    </details>
  );
}

export function CatalogFilters({
  basePath,
  query,
  facets,
  labels,
}: {
  basePath: string;
  query: ProductQuery;
  facets: Schemas["Facets"];
  labels: FilterLabels;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [priceMin, setPriceMin] = useState(query.price_min?.toString() ?? "");
  const [priceMax, setPriceMax] = useState(query.price_max?.toString() ?? "");
  const sizes = list(query.size);
  const colors = list(query.color);

  const update = (changes: Partial<ProductQuery>) => {
    const next = { ...query, ...changes };
    startTransition(() => router.push(`${basePath}${toSearchString(next)}`, { scroll: false }));
  };

  const activeCount =
    sizes.length + colors.length + (query.price_min !== undefined || query.price_max !== undefined ? 1 : 0) + (query.in_stock ? 1 : 0);

  return (
    <div
      className={`flex min-h-15 flex-wrap items-center justify-between gap-x-6 gap-y-2 border-y border-line transition-opacity ${pending ? "opacity-60" : ""}`}
      aria-busy={pending}
    >
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
        {facets.sizes.length > 0 && (
          <Dropdown label={labels.size} active={sizes.length}>
            <div className="flex flex-wrap gap-2">
              {facets.sizes.map((size) => (
                <button
                  key={size}
                  type="button"
                  aria-pressed={sizes.includes(size)}
                  onClick={() => update({ size: toggle(sizes, size).join(",") || undefined })}
                  className={`h-11 min-w-12 rounded-sm border px-3 text-sm font-medium ${
                    sizes.includes(size) ? "border-ink bg-ink text-white" : "border-line-strong hover:border-ink"
                  }`}
                >
                  {size}
                </button>
              ))}
            </div>
          </Dropdown>
        )}
        {facets.colors.length > 0 && (
          <Dropdown label={labels.color} active={colors.length}>
            <div className="flex flex-col">
              {facets.colors.map((color) => (
                <label key={color.slug} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
                  <input
                    type="checkbox"
                    checked={colors.includes(color.slug)}
                    onChange={() => update({ color: toggle(colors, color.slug).join(",") || undefined })}
                    className="size-4 accent-ink"
                  />
                  <span className="size-4 rounded-full border border-line-strong" style={{ background: color.hex }} />
                  {color.name}
                </label>
              ))}
            </div>
          </Dropdown>
        )}
        {facets.price.min !== null && facets.price.max !== null && facets.price.min !== facets.price.max && (
          <Dropdown label={labels.price} active={query.price_min !== undefined || query.price_max !== undefined ? 1 : 0}>
            <form
              className="flex flex-col gap-3"
              onSubmit={(event) => {
                event.preventDefault();
                const min = Number.parseInt(priceMin, 10);
                const max = Number.parseInt(priceMax, 10);
                update({
                  price_min: Number.isFinite(min) ? min : undefined,
                  price_max: Number.isFinite(max) ? max : undefined,
                });
              }}
            >
              <div className="flex gap-2">
                <label className="flex flex-1 flex-col gap-1 text-xs text-graphite">
                  {labels.priceFrom}
                  <input
                    inputMode="numeric"
                    value={priceMin}
                    placeholder={String(facets.price.min)}
                    onChange={(event) => setPriceMin(event.target.value.replace(/\D/g, ""))}
                    className="h-11 rounded-sm border border-line-strong px-3 text-sm text-ink"
                  />
                </label>
                <label className="flex flex-1 flex-col gap-1 text-xs text-graphite">
                  {labels.priceTo}
                  <input
                    inputMode="numeric"
                    value={priceMax}
                    placeholder={String(facets.price.max)}
                    onChange={(event) => setPriceMax(event.target.value.replace(/\D/g, ""))}
                    className="h-11 rounded-sm border border-line-strong px-3 text-sm text-ink"
                  />
                </label>
              </div>
              <button type="submit" className="h-11 rounded-sm bg-ink text-sm font-semibold text-white">
                {labels.apply}
              </button>
            </form>
          </Dropdown>
        )}
        <label className="flex h-11 cursor-pointer items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            checked={!!query.in_stock}
            onChange={(event) => update({ in_stock: event.target.checked || undefined })}
            className="size-4.5 accent-ink"
          />
          {labels.inStock}
        </label>
        {activeCount > 0 && (
          <button
            type="button"
            onClick={() => {
              setPriceMin("");
              setPriceMax("");
              update({ size: undefined, color: undefined, price_min: undefined, price_max: undefined, in_stock: undefined });
            }}
            className="h-11 text-sm text-graphite underline"
          >
            {labels.reset}
          </button>
        )}
      </div>
      <label className="flex items-center gap-2 text-sm">
        {labels.sort}
        <select
          value={query.sort ?? (query.q ? "" : "new")}
          onChange={(event) => update({ sort: (event.target.value || undefined) as ProductQuery["sort"] })}
          className="h-10 rounded-sm border border-line-strong bg-white px-2.5"
        >
          {query.q && <option value="">—</option>}
          <option value="new">{labels.sortNew}</option>
          <option value="popular">{labels.sortPopular}</option>
          <option value="price_asc">{labels.sortPriceAsc}</option>
          <option value="price_desc">{labels.sortPriceDesc}</option>
        </select>
      </label>
    </div>
  );
}
