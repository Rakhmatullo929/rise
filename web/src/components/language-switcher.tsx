"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";

import { LOCALE_LABELS, LOCALES, type Locale } from "@rise/shared";

/** Переключает язык, оставаясь на той же странице с теми же фильтрами. */
export function LanguageSwitcher({ locale, label }: { locale: Locale; label: string }) {
  const pathname = usePathname();
  const query = useSearchParams().toString();

  return (
    <nav aria-label={label} className="flex gap-1 font-medium">
      {LOCALES.map((item) => {
        const path = pathname.replace(/^\/(ru|uz|en)(?=\/|$)/, `/${item}`);
        return (
          <Link
            key={item}
            href={query ? `${path}?${query}` : path}
            hrefLang={item}
            aria-current={item === locale ? "true" : undefined}
            onClick={() => {
              document.cookie = `NEXT_LOCALE=${item}; path=/; max-age=31536000; samesite=lax`;
            }}
            className={`inline-flex min-h-11 min-w-11 items-center justify-center ${
              item === locale ? "text-white" : "text-on-ink-muted hover:text-white"
            }`}
          >
            {LOCALE_LABELS[item]}
          </Link>
        );
      })}
    </nav>
  );
}

export function LanguageSwitcherFallback({ locale }: { locale: Locale }) {
  return (
    <div className="flex gap-1 font-medium">
      {LOCALES.map((item) => (
        <a
          key={item}
          href={`/${item}`}
          className={`inline-flex min-h-11 min-w-11 items-center justify-center ${
            item === locale ? "text-white" : "text-on-ink-muted"
          }`}
        >
          {LOCALE_LABELS[item]}
        </a>
      ))}
    </div>
  );
}
