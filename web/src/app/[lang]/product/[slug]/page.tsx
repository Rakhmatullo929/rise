import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { LOCALES, type Locale } from "@rise/shared";

import { ProductCard, ProductGrid } from "@/components/product-card";
import { ProductView } from "@/components/product/product-view";
import { getProduct } from "@/lib/data";
import { getDictionary, getLocale, type Dictionary } from "@/lib/dictionaries";
import { catalogHref, productHref } from "@/lib/urls";

export async function generateMetadata({ params }: PageProps<"/[lang]/product/[slug]">): Promise<Metadata> {
  const [{ slug }, locale] = await Promise.all([params, getLocale()]);
  const product = await getProduct(locale, slug);
  if (!product) {
    // Для поисковых роботов метаданные готовятся до ответа — так они получат статус 404.
    notFound();
  }
  const description = product.description.slice(0, 160) || product.name;
  return {
    title: `${product.name} — Rise`,
    description,
    alternates: {
      canonical: productHref(locale, slug),
      languages: Object.fromEntries(LOCALES.map((item) => [item, productHref(item, slug)])),
    },
    openGraph: { title: product.name, description, images: product.image ? [product.image] : [] },
  };
}

function Details({ product, dict }: { product: NonNullable<Awaited<ReturnType<typeof getProduct>>>; dict: Dictionary }) {
  const sections = [
    [dict.product.description, product.description],
    [dict.product.composition, [product.composition, product.care].filter(Boolean).join("\n\n")],
    [dict.product.fit, product.fit],
  ].filter(([, text]) => text);
  return (
    <div className="mt-6">
      {sections.map(([title, text], index) => (
        <details key={title} open={index === 0} className="group border-t border-line last:border-b">
          <summary className="flex h-14 cursor-pointer list-none items-center justify-between font-semibold [&::-webkit-details-marker]:hidden">
            {title}
            <span aria-hidden="true" className="text-xl font-normal group-open:rotate-45">
              +
            </span>
          </summary>
          <p className="mb-5 whitespace-pre-line text-graphite">{text}</p>
        </details>
      ))}
    </div>
  );
}

async function ProductContent({
  locale,
  dict,
  params,
  searchParams,
}: {
  locale: Locale;
  dict: Dictionary;
  params: PageProps<"/[lang]/product/[slug]">["params"];
  searchParams: PageProps<"/[lang]/product/[slug]">["searchParams"];
}) {
  const [{ slug }, query] = await Promise.all([params, searchParams]);
  const product = await getProduct(locale, slug);
  if (!product) {
    notFound();
  }

  const prices = product.variants.map((variant) => variant.price);
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    description: product.description || undefined,
    image: product.colors.flatMap((color) => color.images),
    brand: { "@type": "Brand", name: "Rise" },
    offers: {
      "@type": "AggregateOffer",
      priceCurrency: "UZS",
      lowPrice: Math.min(...prices, product.price),
      highPrice: Math.max(...prices, product.price),
      offerCount: product.variants.length,
      availability: product.in_stock ? "https://schema.org/InStock" : "https://schema.org/OutOfStock",
    },
  };
  const color = Array.isArray(query.color) ? query.color[0] : query.color;

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }}
      />
      <nav aria-label="breadcrumbs" className="flex flex-wrap gap-2 text-[13px] text-graphite">
        <Link href={`/${locale}`}>{dict.nav.home}</Link>
        {product.category.map((item) => (
          <span key={item.slug} className="flex gap-2">
            <span aria-hidden="true">/</span>
            <Link href={catalogHref(locale, item.slug)}>{item.name}</Link>
          </span>
        ))}
        <span aria-hidden="true">/</span>
        <span className="text-ink">{product.name}</span>
      </nav>
      <div className="mt-6">
        <ProductView
          product={product}
          locale={locale}
          initialColor={color}
          labels={{ ...dict.product, new: dict.card.new }}
        >
          <Details product={product} dict={dict} />
        </ProductView>
      </div>
      {product.related.length > 0 && (
        <section className="mt-24">
          <h2 className="mb-8 text-[32px] leading-9 font-semibold tracking-[-0.02em]">{dict.product.related}</h2>
          <ProductGrid>
            {product.related.map((item) => (
              <ProductCard
                key={item.slug}
                product={item}
                locale={locale}
                labels={{ new: dict.card.new, outOfStock: dict.card.outOfStock }}
              />
            ))}
          </ProductGrid>
        </section>
      )}
    </>
  );
}

export default async function ProductPage({ params, searchParams }: PageProps<"/[lang]/product/[slug]">) {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  return (
    <main className="mx-auto w-full max-w-[1360px] px-4 pt-6 sm:px-10">
      <Suspense
        fallback={
          <div aria-hidden="true" className="mt-10 flex flex-wrap gap-12">
            <div className="aspect-[4/5] flex-[3_1_560px] bg-sand-light" />
            <div className="flex-[2_1_380px] space-y-4">
              <div className="h-9 w-2/3 bg-sand-light" />
              <div className="h-7 w-1/3 bg-sand-light" />
            </div>
          </div>
        }
      >
        <ProductContent locale={locale} dict={dict} params={params} searchParams={searchParams} />
      </Suspense>
    </main>
  );
}
