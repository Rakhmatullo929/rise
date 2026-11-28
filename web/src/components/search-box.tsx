"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

import type { Schemas } from "@rise/api-client";
import { formatPrice, type Locale } from "@rise/shared";

import { browserApi } from "@/lib/browser-api";
import { catalogHref, productHref, searchHref } from "@/lib/urls";

type Labels = { placeholder: string; products: string; categories: string; submit: string };

/** Строка поиска с подсказками: товары и категории появляются после двух букв. */
export function SearchBox({ locale, labels, initial = "" }: { locale: Locale; labels: Labels; initial?: string }) {
  const router = useRouter();
  const listId = useId();
  const [query, setQuery] = useState(initial);
  const [suggest, setSuggest] = useState<Schemas["Suggest"] | null>(null);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) {
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      const { data } = await browserApi(locale).GET("/api/v1/catalog/suggest", {
        params: { query: { q } },
        signal: controller.signal,
      });
      if (data) {
        setSuggest(data);
      }
    }, 200);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, locale]);

  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  // Подсказки показываем только для запроса от двух букв; старые ответы не сбрасываем, а скрываем.
  const visible = query.trim().length >= 2 ? suggest : null;
  const hasResults = !!visible && (visible.products.length > 0 || visible.categories.length > 0);

  return (
    <form
      ref={box}
      role="search"
      className="relative w-full"
      onSubmit={(event) => {
        event.preventDefault();
        if (query.trim()) {
          setOpen(false);
          router.push(searchHref(locale, query.trim()));
        }
      }}
    >
      <label className="flex h-11 items-center gap-2 rounded-pill border border-line-strong bg-white pr-1 pl-4 focus-within:border-ink">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="M20 20l-3.5-3.5" />
        </svg>
        <span className="sr-only">{labels.placeholder}</span>
        <input
          type="search"
          value={query}
          placeholder={labels.placeholder}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(event) => event.key === "Escape" && setOpen(false)}
          aria-controls={listId}
          aria-expanded={open && hasResults}
          role="combobox"
          aria-autocomplete="list"
          className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-muted"
        />
        <button type="submit" className="sr-only">
          {labels.submit}
        </button>
      </label>
      {open && hasResults && (
        <div
          id={listId}
          className="absolute top-12 right-0 left-0 z-30 border border-line bg-white p-2 shadow-[0_12px_32px_rgba(18,17,16,0.12)]"
        >
          {visible.products.length > 0 && (
            <ul aria-label={labels.products}>
              {visible.products.map((item) => (
                <li key={item.slug}>
                  <Link
                    href={productHref(locale, item.slug)}
                    onClick={() => setOpen(false)}
                    className="flex items-center gap-3 rounded-sm p-2 hover:bg-sand-light"
                  >
                    <span className="relative size-12 shrink-0 bg-sand">
                      {item.image && <Image src={item.image} alt="" fill sizes="48px" className="object-contain p-1" />}
                    </span>
                    <span className="flex flex-col text-sm">
                      <span className="font-medium">{item.name}</span>
                      <span className="text-graphite">{formatPrice(item.price, locale)}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {visible.categories.length > 0 && (
            <ul aria-label={labels.categories} className="mt-1 flex flex-wrap gap-2 border-t border-line p-2">
              {visible.categories.map((item) => (
                <li key={item.slug}>
                  <Link
                    href={catalogHref(locale, item.slug)}
                    onClick={() => setOpen(false)}
                    className="inline-flex h-9 items-center rounded-pill border border-line-strong px-4 text-sm hover:border-ink"
                  >
                    {item.name}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </form>
  );
}
