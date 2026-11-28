import Link from "next/link";
import { notFound } from "next/navigation";

import type { Schemas } from "@rise/api-client";
import type { Locale } from "@rise/shared";

import { CatalogFilters } from "@/components/catalog/filters";
import { LoadMore } from "@/components/catalog/load-more";
import { parseQuery, type RawSearchParams } from "@/components/catalog/query";
import { GridSkeleton, ProductCard, ProductGrid } from "@/components/product-card";
import { getCategories, getFacets, getProducts } from "@/lib/data";
import type { Dictionary } from "@/lib/dictionaries";
import { plural } from "@/lib/plural";
import { catalogHref, searchHref } from "@/lib/urls";

type CategoryTree = Schemas["Category"][];

/** Категория по адресу и её верхний уровень — для заголовка, крошек и подкатегорий. */
export function findCategory(tree: CategoryTree, slug: string) {
  for (const top of tree) {
    if (top.slug === slug) {
      return { current: { slug: top.slug, name: top.name }, top };
    }
    const child = top.children.find((item) => item.slug === slug);
    if (child) {
      return { current: child, top };
    }
  }
  return null;
}

export async function CatalogView({
  locale,
  dict,
  searchParams,
  categorySlug,
  mode = "catalog",
}: {
  locale: Locale;
  dict: Dictionary;
  searchParams: Promise<RawSearchParams>;
  categorySlug?: Promise<string> | string;
  mode?: "catalog" | "search";
}) {
  const [raw, slug] = await Promise.all([searchParams, categorySlug]);
  const query = { ...parseQuery(raw), category: slug };
  const [tree, products, facets] = await Promise.all([
    getCategories(locale),
    getProducts(locale, query),
    getFacets(locale, query),
  ]);

  const found = slug ? findCategory(tree, slug) : null;
  if (slug && !found) {
    notFound();
  }

  const title =
    mode === "search" ? `${dict.search.resultsFor} «${query.q ?? ""}»` : (found?.current.name ?? dict.catalog.title);
  const basePath = mode === "search" ? `/${locale}/search` : catalogHref(locale, slug);
  const cardLabels = { new: dict.card.new, outOfStock: dict.card.outOfStock };
  const subcategories = found?.top.children ?? (mode === "catalog" && !slug ? tree : []);

  return (
    <>
      <nav aria-label="breadcrumbs" className="flex gap-2 text-[13px] text-graphite">
        <Link href={`/${locale}`}>{dict.nav.home}</Link>
        <span aria-hidden="true">/</span>
        {found && found.top.slug !== found.current.slug ? (
          <>
            <Link href={catalogHref(locale, found.top.slug)}>{found.top.name}</Link>
            <span aria-hidden="true">/</span>
          </>
        ) : null}
        <span className="text-ink">{mode === "search" ? dict.search.title : (found?.current.name ?? dict.catalog.title)}</span>
      </nav>
      <h1 className="mt-4 text-[clamp(32px,4vw,48px)] leading-[1.1] font-semibold tracking-[-0.03em] uppercase">{title}</h1>

      {subcategories.length > 0 && (
        <div className="mt-6 flex flex-wrap gap-2">
          {found && (
            <Link
              href={catalogHref(locale, found.top.slug)}
              aria-current={found.top.slug === found.current.slug ? "page" : undefined}
              className="inline-flex h-10 items-center rounded-pill border border-line-strong px-4.5 text-sm font-medium aria-[current=page]:border-ink aria-[current=page]:bg-ink aria-[current=page]:text-white"
            >
              {dict.nav.all}
            </Link>
          )}
          {subcategories.map((item) => (
            <Link
              key={item.slug}
              href={catalogHref(locale, item.slug)}
              aria-current={item.slug === slug ? "page" : undefined}
              className="inline-flex h-10 items-center rounded-pill border border-line-strong px-4.5 text-sm font-medium hover:border-ink aria-[current=page]:border-ink aria-[current=page]:bg-ink aria-[current=page]:text-white"
            >
              {item.name}
            </Link>
          ))}
        </div>
      )}

      <div className="mt-6">
        <CatalogFilters
          basePath={basePath}
          query={query}
          facets={facets}
          labels={{
            size: dict.catalog.size,
            color: dict.catalog.color,
            price: dict.catalog.price,
            priceFrom: dict.catalog.priceFrom,
            priceTo: dict.catalog.priceTo,
            apply: dict.catalog.apply,
            inStock: dict.catalog.inStock,
            reset: dict.catalog.reset,
            sort: dict.catalog.sort,
            sortNew: dict.catalog.sortNew,
            sortPriceAsc: dict.catalog.sortPriceAsc,
            sortPriceDesc: dict.catalog.sortPriceDesc,
            sortPopular: dict.catalog.sortPopular,
          }}
        />
      </div>

      <p className="mt-6 text-sm text-graphite">{plural(locale, products.count, dict.catalog.products)}</p>

      {products.results.length === 0 ? (
        <p className="mt-10 text-lg">{mode === "search" ? dict.search.empty : dict.catalog.empty}</p>
      ) : (
        <div className="mt-6">
          <ProductGrid>
            {products.results.map((product, index) => (
              <ProductCard key={product.slug} product={product} locale={locale} labels={cardLabels} preload={index < 4} morph />
            ))}
          </ProductGrid>
          <LoadMore
            key={JSON.stringify(query)}
            locale={locale}
            query={query}
            total={products.count}
            firstPageSize={products.results.length}
            labels={{ showMore: dict.catalog.showMore, shown: dict.catalog.shown, loading: dict.catalog.loading }}
            cardLabels={cardLabels}
          />
        </div>
      )}
      {mode === "search" && query.q && products.count === 0 && (
        <Link href={searchHref(locale, "")} className="sr-only">
          {dict.search.title}
        </Link>
      )}
    </>
  );
}

export function CatalogSkeleton() {
  return (
    <div aria-hidden="true">
      <div className="h-5 w-48 bg-sand-light" />
      <div className="mt-4 h-12 w-80 bg-sand-light" />
      <div className="mt-6 h-15 border-y border-line" />
      <div className="mt-12">
        <GridSkeleton />
      </div>
    </div>
  );
}
