import Link from "next/link";

import { formatPhone, LOCALE_LABELS, LOCALES } from "@rise/shared";

import { getDictionary, getLocale } from "@/lib/dictionaries";

const STORE_PHONE = "+998509008858";

export async function SiteHeader() {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);

  return (
    <header>
      <div className="bg-ink text-white">
        <div className="mx-auto flex min-h-11 max-w-[1360px] flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 text-xs sm:px-10">
          <span>{dict.topBar.delivery}</span>
          <span className="text-on-ink-muted">
            {dict.topBar.hours} ·{" "}
            <a href={`tel:${STORE_PHONE}`} className="text-white">
              {formatPhone(STORE_PHONE)}
            </a>
          </span>
          <nav aria-label="Язык" className="flex gap-1 font-medium">
            {LOCALES.map((item) => (
              <Link
                key={item}
                href={`/${item}`}
                hrefLang={item}
                aria-current={item === locale ? "true" : undefined}
                className={`inline-flex min-h-11 min-w-11 items-center justify-center ${
                  item === locale ? "text-white" : "text-on-ink-muted hover:text-white"
                }`}
              >
                {LOCALE_LABELS[item]}
              </Link>
            ))}
          </nav>
        </div>
      </div>
      <div className="border-b border-line">
        <div className="mx-auto flex min-h-19 max-w-[1360px] items-center justify-center px-4 sm:px-10">
          <Link
            href={`/${locale}`}
            aria-label="Rise — на главную"
            className="pl-[0.22em] text-[28px] leading-none font-bold tracking-[0.22em]"
          >
            RISE
          </Link>
        </div>
      </div>
    </header>
  );
}
