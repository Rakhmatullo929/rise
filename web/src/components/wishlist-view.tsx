"use client";

import { useEffect, useState } from "react";

import type { Schemas } from "@rise/api-client";

import { ProductCard, ProductGrid } from "@/components/product-card";
import { useSession } from "@/components/session/session-provider";

export function WishlistView() {
  const { api, dict, locale, wishlist, toggleWish } = useSession();
  const [products, setProducts] = useState<Schemas["ProductCard"][] | null>(null);

  useEffect(() => {
    void api.GET("/api/v1/wishlist").then(({ data }) => setProducts(data ?? []));
  }, [api]);

  if (!products) {
    return null;
  }
  const visible = products.filter((product) => wishlist.has(product.slug));
  if (visible.length === 0) {
    return <p className="text-lg">{dict.wishlist.empty}</p>;
  }
  return (
    <ProductGrid>
      {visible.map((product) => (
        <div key={product.slug} className="relative">
          <ProductCard product={product} locale={locale} labels={{ new: dict.card.new, outOfStock: dict.card.outOfStock }} morph />
          <button
            type="button"
            onClick={() => void toggleWish(product.slug)}
            aria-label={`${dict.wishlist.remove}: ${product.name}`}
            className="absolute top-2 right-2 flex size-11 items-center justify-center rounded-full bg-white/80"
          >
            ✕
          </button>
        </div>
      ))}
    </ProductGrid>
  );
}
