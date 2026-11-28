import Image from "next/image";
import { ViewTransition } from "react";
import Link from "next/link";

import type { Schemas } from "@rise/api-client";
import type { Locale } from "@rise/shared";

import { Price } from "@/components/price";
import { productHref } from "@/lib/urls";

export type CardLabels = { new: string; outOfStock: string };

export function Badge({ tone, children }: { tone: "kraft" | "ink"; children: React.ReactNode }) {
  return (
    <span
      className={`inline-flex h-6 items-center gap-1.5 pr-2.5 pl-2 text-[11px] font-semibold tracking-[0.08em] uppercase ${
        tone === "kraft" ? "bg-kraft text-ink" : "bg-ink text-white"
      }`}
    >
      <span aria-hidden="true" className="size-[5px] rounded-full bg-sand" />
      {children}
    </span>
  );
}

export function ProductCard({
  product,
  locale,
  labels,
  preload = false,
  morph = false,
}: {
  product: Schemas["ProductCard"];
  locale: Locale;
  labels: CardLabels;
  preload?: boolean;
  /** Фото «перелетает» в карточку товара. Только там, где товар на странице один раз: одинаковые имена ломают переход. */
  morph?: boolean;
}) {
  const href = productHref(locale, product.slug);
  return (
    <article className="relative flex flex-col gap-3.5">
      <Link href={href} className="group relative block aspect-[13/20] overflow-hidden bg-sand" tabIndex={-1} aria-hidden="true">
        {product.image && (
          <ViewTransition name={morph ? `product-${product.slug}` : undefined} share={morph ? "morph" : "none"} default="none">
            <Image
              src={product.image}
              alt=""
              fill
              preload={preload}
              sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 25vw"
              className="object-contain p-[12%] transition-transform duration-500 ease-out group-hover:scale-[1.04] motion-reduce:transition-none motion-reduce:group-hover:scale-100"
            />
          </ViewTransition>
        )}
        {!product.in_stock && (
          <span className="absolute inset-x-0 bottom-0 bg-white/80 py-2 text-center text-xs font-medium">
            {labels.outOfStock}
          </span>
        )}
      </Link>
      <div className="absolute top-3 left-3 flex flex-col items-start gap-1.5">
        {product.discount_percent ? <Badge tone="ink">−{product.discount_percent}%</Badge> : null}
        {product.is_new && !product.discount_percent ? <Badge tone="kraft">{labels.new}</Badge> : null}
      </div>
      <div className="flex flex-col gap-1.5">
        <Link href={href} className="font-medium hover:underline">
          {product.name}
        </Link>
        <Price price={product.price} oldPrice={product.old_price} locale={locale} />
        {product.colors.length > 1 && (
          <ul className="flex gap-1.5" aria-label={product.colors.map((color) => color.name).join(", ")}>
            {product.colors.slice(0, 5).map((color) => (
              <li
                key={color.slug}
                title={color.name}
                className="size-3.5 rounded-full border border-line-strong"
                style={{ background: color.hex }}
              />
            ))}
          </ul>
        )}
      </div>
    </article>
  );
}

export function ProductGrid({ children }: { children: React.ReactNode }) {
  return <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 lg:grid-cols-4">{children}</div>;
}

export function GridSkeleton({ count = 8 }: { count?: number }) {
  return (
    <ProductGrid>
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="flex animate-pulse flex-col gap-3.5" aria-hidden="true">
          <div className="aspect-[13/20] bg-sand-light" />
          <div className="h-4 w-2/3 bg-sand-light" />
          <div className="h-4 w-1/3 bg-sand-light" />
        </div>
      ))}
    </ProductGrid>
  );
}
