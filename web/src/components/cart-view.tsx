"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";

import type { Schemas } from "@rise/api-client";
import { formatPrice } from "@rise/shared";

import { useSession } from "@/components/session/session-provider";
import { apiErrorMessage } from "@/lib/browser-api";
import { plural } from "@/lib/plural";
import { catalogHref, productHref } from "@/lib/urls";

type Cart = Schemas["Cart"];

export function CartView() {
  const { api, dict, locale, setCart } = useSession();
  const t = dict.cart;
  const [cart, setLocalCart] = useState<Cart | null>(null);
  const [error, setError] = useState("");

  const apply = (data: Cart | undefined, apiError?: unknown) => {
    if (data) {
      setLocalCart(data);
      setCart(data);
      setError("");
    } else if (apiError) {
      setError(apiErrorMessage(apiError, dict.errors));
    }
  };

  useEffect(() => {
    void api.GET("/api/v1/cart").then(({ data, error: apiError }) => apply(data, apiError));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api]);

  const update = async (id: number, quantity: number) => {
    const { data, error: apiError } = await api.PATCH("/api/v1/cart/items/{id}", {
      params: { path: { id } },
      body: { quantity },
    });
    apply(data, apiError);
  };

  const remove = async (id: number) => {
    const { data, error: apiError } = await api.DELETE("/api/v1/cart/items/{id}", { params: { path: { id } } });
    apply(data, apiError);
  };

  if (!cart) {
    return <p className="text-graphite">{t.loading}</p>;
  }
  if (cart.items.length === 0) {
    return (
      <div className="flex flex-col items-start gap-5">
        <p className="text-lg">{t.empty}</p>
        <Link href={catalogHref(locale)} className="inline-flex min-h-13 items-center rounded-sm bg-ink px-7 font-semibold text-white">
          {t.toCatalog}
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-start gap-x-12 gap-y-8">
      <ul className="min-w-0 flex-[3_1_520px] border-t border-line">
        {cart.items.map((item) => {
          const unavailable = item.notices.includes("unavailable");
          return (
            <li key={item.id} className={`flex gap-4 border-b border-line py-4 ${unavailable ? "opacity-60" : ""}`}>
              <Link href={productHref(locale, item.product_slug, item.color.slug)} className="relative h-32 w-26 shrink-0 bg-sand">
                {item.image && <Image src={item.image} alt="" fill sizes="104px" className="object-contain p-2" />}
              </Link>
              <div className="flex min-w-0 flex-1 flex-col gap-2">
                <div className="flex justify-between gap-3">
                  <div className="flex flex-col">
                    <Link href={productHref(locale, item.product_slug, item.color.slug)} className="font-medium hover:underline">
                      {item.name}
                    </Link>
                    <span className="text-[13px] text-graphite">
                      {item.color.name}
                      {item.size ? ` · ${item.size}` : ""}
                    </span>
                  </div>
                  <button type="button" onClick={() => void remove(item.id)} aria-label={`${t.remove}: ${item.name}`} className="size-11 shrink-0 text-graphite">
                    ✕
                  </button>
                </div>
                {item.notices.map((code) => (
                  <p key={code} className="text-[13px] text-kraft-dark">
                    {t[code].replace("{price}", formatPrice(item.previous_price ?? 0, locale))}
                  </p>
                ))}
                <div className="mt-auto flex items-center justify-between gap-3">
                  {!unavailable && (
                    <div className="flex h-11 items-center rounded-pill border border-line-strong">
                      <button
                        type="button"
                        aria-label={t.decrease}
                        disabled={item.quantity <= 1}
                        onClick={() => void update(item.id, item.quantity - 1)}
                        className="size-11 disabled:opacity-40"
                      >
                        −
                      </button>
                      <span className="w-6 text-center font-medium">{item.quantity}</span>
                      <button
                        type="button"
                        aria-label={t.increase}
                        disabled={item.quantity >= item.max_quantity}
                        onClick={() => void update(item.id, item.quantity + 1)}
                        className="size-11 disabled:opacity-40"
                      >
                        +
                      </button>
                    </div>
                  )}
                  <span className="ml-auto font-medium">{formatPrice(item.line_total, locale)}</span>
                </div>
              </div>
            </li>
          );
        })}
      </ul>

      <aside className="flex min-w-0 flex-[2_1_320px] flex-col gap-2 bg-sand-light p-7">
        <div className="flex justify-between">
          <span className="text-graphite">
            {t.subtotal}, {plural(locale, cart.count, t.items)}
          </span>
          <span>{formatPrice(cart.subtotal, locale)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-graphite">{t.delivery}</span>
          <span>{t.deliveryLater}</span>
        </div>
        <div className="mt-2 flex items-baseline justify-between border-t border-ink pt-3">
          <span className="font-semibold">{t.total}</span>
          <span className="text-2xl font-semibold">{formatPrice(cart.subtotal, locale)}</span>
        </div>
        {cart.count > 0 ? (
          <Link
            href={`/${locale}/checkout`}
            className="mt-4 flex h-14 items-center justify-center rounded-sm bg-ink text-base font-semibold text-white"
          >
            {t.checkout}
          </Link>
        ) : (
          <span className="mt-4 flex h-14 items-center justify-center rounded-sm bg-ink text-base font-semibold text-white opacity-50">
            {t.checkout}
          </span>
        )}
        <p role="status" className="min-h-5 text-sm text-graphite">
          {error}
        </p>
      </aside>
    </div>
  );
}
