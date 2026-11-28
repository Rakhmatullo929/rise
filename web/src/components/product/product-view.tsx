"use client";

import Image from "next/image";
import { useEffect, useMemo, useRef, useState, ViewTransition } from "react";

import type { Schemas } from "@rise/api-client";
import type { Locale } from "@rise/shared";

import { Price } from "@/components/price";
import { Badge } from "@/components/product-card";
import { useSession } from "@/components/session/session-provider";
import { track } from "@/lib/analytics";
import { apiErrorMessage } from "@/lib/browser-api";

type Product = Schemas["ProductDetail"];

export type ProductLabels = {
  color: string;
  size: string;
  chooseSize: string;
  sizeChart: string;
  addToCart: string;
  cartSoon: string;
  outOfStock: string;
  lowStock: string;
  close: string;
  photo: string;
  new: string;
  deliveryAll: string;
  payment: string;
  pickup: string;
};

/** Галерея и выбор цвета и размера: фото, цена и наличие меняются вместе с выбором. */
export function ProductView({
  product,
  locale,
  labels,
  initialColor,
  children,
}: {
  product: Product;
  locale: Locale;
  labels: ProductLabels;
  initialColor?: string;
  children?: React.ReactNode;
}) {
  const startColor = product.colors.find((c) => c.slug === initialColor)?.slug ?? product.colors[0]?.slug ?? "";
  const [colorSlug, setColorSlug] = useState(startColor);
  const [size, setSize] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [adding, setAdding] = useState(false);
  const chart = useRef<HTMLDialogElement>(null);
  const session = useSession();
  const inWishlist = session.wishlist.has(product.slug);

  useEffect(() => {
    track("product_view", { product_slug: product.slug });
  }, [product.slug]);

  const addToCart = async () => {
    if (hasSizes && !size) {
      setNotice(labels.chooseSize);
      return;
    }
    if (!selected) {
      return;
    }
    setAdding(true);
    const { data, error } = await session.api.POST("/api/v1/cart/items", { body: { variant_id: selected.id, quantity: 1 } });
    setAdding(false);
    if (data) {
      session.setCart(data);
      setNotice(session.dict.cart.added);
      track("add_to_cart", { product_slug: product.slug, value: selected.price });
    } else {
      setNotice(apiErrorMessage(error, session.dict.errors));
    }
  };

  const color = product.colors.find((c) => c.slug === colorSlug) ?? product.colors[0];
  const variants = useMemo(() => product.variants.filter((v) => v.color === colorSlug), [product.variants, colorSlug]);
  const hasSizes = product.sizes.length > 0;
  const selected = hasSizes ? variants.find((v) => v.size === size) : variants[0];
  const price = selected?.price ?? product.price;
  const oldPrice = selected ? selected.old_price : product.old_price;
  const images = color?.images ?? [];

  const chooseColor = (slug: string) => {
    setColorSlug(slug);
    setNotice("");
    const next = product.variants.find((v) => v.color === slug && v.size === size);
    if (!next || next.stock_level === "out") {
      setSize(null);
    }
    const url = new URL(window.location.href);
    url.searchParams.set("color", slug);
    window.history.replaceState(null, "", url);
  };

  return (
    <div className="flex flex-wrap items-start gap-x-12 gap-y-8">
      <div className="grid min-w-0 flex-[3_1_560px] grid-cols-2 gap-3">
        {(images.length ? images : [null]).map((src, index) => (
          <div key={src ?? index} className={`relative aspect-[4/5] bg-sand ${index === 0 && images.length % 2 ? "col-span-2" : ""}`}>
            {src && (
              <ViewTransition
                name={index === 0 ? `product-${product.slug}` : undefined}
                share={index === 0 ? "morph" : "none"}
                default="none"
              >
                <Image
                  src={src}
                  alt={index === 0 ? `${product.name}, ${color?.name ?? ""}` : `${labels.photo} ${index + 1}`}
                  fill
                  preload={index === 0}
                  sizes="(max-width: 1024px) 100vw, 40vw"
                  className="animate-fade-in object-contain p-[10%]"
                />
              </ViewTransition>
            )}
          </div>
        ))}
      </div>

      <div className="flex min-w-0 flex-[2_1_380px] flex-col">
        <div className="flex gap-2">
          {product.discount_percent ? <Badge tone="ink">−{product.discount_percent}%</Badge> : null}
          {product.is_new && !product.discount_percent ? <Badge tone="kraft">{labels.new}</Badge> : null}
        </div>
        <h1 className="mt-3 text-[32px] leading-[38px] font-semibold tracking-[-0.02em]">{product.name}</h1>
        <Price price={price} oldPrice={oldPrice} locale={locale} className="mt-2 text-[22px] leading-[30px]" />

        {product.colors.length > 0 && (
          <fieldset className="mt-6 flex flex-col gap-2.5 border-t border-line pt-6">
            <legend className="float-left mb-2.5 w-full">
              <span className="text-graphite">{labels.color}:</span> {color?.name}
            </legend>
            <div className="flex gap-2.5">
              {product.colors.map((item) => (
                <button
                  key={item.slug}
                  type="button"
                  aria-label={item.name}
                  aria-pressed={item.slug === colorSlug}
                  onClick={() => chooseColor(item.slug)}
                  className={`size-9 rounded-full border-2 border-white outline outline-1 ${
                    item.slug === colorSlug ? "outline-ink" : "outline-line-strong hover:outline-graphite"
                  }`}
                  style={{ background: item.hex }}
                />
              ))}
            </div>
          </fieldset>
        )}

        {hasSizes && (
          <fieldset className="mt-6 flex flex-col gap-2.5">
            <legend className="float-left mb-2.5 flex w-full justify-between">
              <span>
                <span className="text-graphite">{labels.size}:</span> {size ?? "—"}
              </span>
              {product.size_chart && (
                <button type="button" onClick={() => chart.current?.showModal()} className="border-b border-ink">
                  {labels.sizeChart}
                </button>
              )}
            </legend>
            <div className="flex flex-wrap gap-2">
              {product.sizes.map((value) => {
                const variant = variants.find((v) => v.size === value);
                const out = !variant || variant.stock_level === "out";
                return (
                  <button
                    key={value}
                    type="button"
                    disabled={out}
                    aria-pressed={size === value}
                    aria-label={out ? `${value}, ${labels.outOfStock}` : value}
                    onClick={() => {
                      setSize(value);
                      setNotice("");
                    }}
                    className={`h-12 min-w-14 rounded-sm border px-3 font-medium ${
                      out
                        ? "border-line bg-sand-light text-muted line-through"
                        : size === value
                          ? "border-ink bg-ink text-white"
                          : "border-line-strong hover:border-ink"
                    }`}
                  >
                    {value}
                  </button>
                );
              })}
            </div>
            {selected?.stock_level === "low" && <p className="text-sm text-kraft-dark">{labels.lowStock}</p>}
          </fieldset>
        )}
        {!hasSizes && selected?.stock_level === "out" && <p className="mt-6 text-sm text-brick">{labels.outOfStock}</p>}

        <div className="mt-7 flex gap-2">
          <button
            type="button"
            disabled={adding || (!hasSizes && selected?.stock_level === "out")}
            onClick={() => void addToCart()}
            className="h-14 flex-1 rounded-sm bg-ink text-base font-semibold text-white disabled:opacity-50"
          >
            {labels.addToCart}
          </button>
          <button
            type="button"
            onClick={() => void session.toggleWish(product.slug)}
            aria-pressed={inWishlist}
            aria-label={inWishlist ? session.dict.wishlist.remove : session.dict.wishlist.add}
            className="flex size-14 items-center justify-center rounded-sm border border-line-strong hover:border-ink"
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill={inWishlist ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" />
            </svg>
          </button>
        </div>
        {color?.tryon_available && (
          <a
            href={`/${locale}/tryon?product=${encodeURIComponent(product.slug)}&color=${encodeURIComponent(color.slug)}`}
            className="mt-2 flex h-14 items-center justify-center gap-2 rounded-sm border border-ink text-base font-semibold hover:bg-ink hover:text-white"
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <path d="M8 3 4 6l2 4 2-1v12h8V9l2 1 2-4-4-3a4 4 0 0 1-8 0z" />
            </svg>
            {session.dict.tryon.cta}
          </a>
        )}
        <p role="status" className="mt-3 min-h-5 text-sm text-graphite">
          {notice}
          {notice === session.dict.cart.added && (
            <a href={`/${locale}/cart`} className="ml-2 text-ink underline">
              {session.dict.cart.open}
            </a>
          )}
        </p>

        <ul className="mt-3 border-t border-line">
          {[labels.deliveryAll, labels.payment, labels.pickup].map((line) => (
            <li key={line} className="flex min-h-11 items-center gap-3 border-b border-line">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#7A6142" strokeWidth="1.5" aria-hidden="true">
                <path d="M5 12.5l4.5 4.5L19 7.5" />
              </svg>
              {line}
            </li>
          ))}
        </ul>

        {children}
      </div>

      {product.size_chart && (
        <dialog
          ref={chart}
          className="m-auto w-[min(560px,calc(100vw-32px))] p-0 backdrop:bg-ink/40"
          onClick={(event) => event.target === event.currentTarget && chart.current?.close()}
        >
          <div className="p-6">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold">{labels.sizeChart}</h2>
              <button type="button" onClick={() => chart.current?.close()} aria-label={labels.close} className="size-11">
                ✕
              </button>
            </div>
            <table className="mt-4 w-full text-left text-sm">
              <thead>
                <tr className="border-b border-ink">
                  <th className="py-2">{labels.size}</th>
                  {product.size_chart.columns.map((column) => (
                    <th key={column} className="py-2">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {product.size_chart.rows.map((row) => (
                  <tr key={row.size} className="border-b border-line">
                    <td className="py-2 font-medium">{row.size}</td>
                    {row.values.map((value, index) => (
                      <td key={index} className="py-2">
                        {value ?? "—"}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            {product.size_chart.note && <p className="mt-3 text-sm text-graphite">{product.size_chart.note}</p>}
          </div>
        </dialog>
      )}
    </div>
  );
}
