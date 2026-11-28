"use client";

import { useState } from "react";

import type { Schemas } from "@rise/api-client";
import type { Locale } from "@rise/shared";

import { ProductCard, ProductGrid, type CardLabels } from "@/components/product-card";
import { browserApi } from "@/lib/browser-api";
import type { ProductQuery } from "@/lib/data";

/** Следующие страницы каталога догружаются в браузере и дописываются под первой. */
export function LoadMore({
  locale,
  query,
  total,
  firstPageSize,
  labels,
  cardLabels,
}: {
  locale: Locale;
  query: ProductQuery;
  total: number;
  firstPageSize: number;
  labels: { showMore: string; shown: string; loading: string };
  cardLabels: CardLabels;
}) {
  const [products, setProducts] = useState<Schemas["ProductCard"][]>([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const shown = firstPageSize + products.length;

  const loadNext = async () => {
    setLoading(true);
    const { data } = await browserApi(locale).GET("/api/v1/catalog/products", {
      params: { query: { ...query, page: page + 1 } },
    });
    setLoading(false);
    if (data) {
      setProducts((current) => [...current, ...data.results]);
      setPage(page + 1);
    }
  };

  return (
    <>
      {products.length > 0 && (
        <div className="mt-10">
          <ProductGrid>
            {products.map((product) => (
              <ProductCard key={product.slug} product={product} locale={locale} labels={cardLabels} />
            ))}
          </ProductGrid>
        </div>
      )}
      {total > firstPageSize && (
        <div className="mt-14 flex flex-col items-center gap-3">
          <span className="text-[13px] text-graphite">
            {labels.shown.replace("{shown}", String(shown)).replace("{total}", String(total))}
          </span>
          {shown < total && (
            <button
              type="button"
              onClick={loadNext}
              disabled={loading}
              className="h-13 rounded-sm border border-ink px-10 font-semibold disabled:opacity-60"
            >
              {loading ? labels.loading : labels.showMore}
            </button>
          )}
        </div>
      )}
    </>
  );
}
