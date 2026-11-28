import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { formatPhone, type Locale } from "@rise/shared";

import { LanguageSwitcher, LanguageSwitcherFallback } from "@/components/language-switcher";
import { SearchBox } from "@/components/search-box";
import { HeaderActions } from "@/components/session/header-actions";
import { getCategories } from "@/lib/data";
import { getDictionary, getLocale, type Dictionary } from "@/lib/dictionaries";
import { catalogHref } from "@/lib/urls";

export const STORE_PHONE = "+998509008858";

async function CategoryNav({ locale, dict }: { locale: Locale; dict: Dictionary }) {
  await connection();
  let categories: Awaited<ReturnType<typeof getCategories>> = [];
  try {
    categories = await getCategories(locale);
  } catch {
    // Без API в шапке остаётся ссылка на весь каталог.
  }
  return (
    <>
      <Link href={catalogHref(locale)} className="hover:underline">
        {dict.nav.catalog}
      </Link>
      {categories.map((category) => (
        <Link key={category.slug} href={catalogHref(locale, category.slug)} className="hover:underline">
          {category.name}
        </Link>
      ))}
    </>
  );
}

export async function SiteHeader() {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);

  return (
    <header style={{ viewTransitionName: "site-header" }}>
      <div className="bg-ink text-white">
        <div className="mx-auto flex min-h-11 max-w-[1360px] flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 text-xs sm:px-10">
          <span className="hidden sm:inline">{dict.topBar.delivery}</span>
          <span className="text-on-ink-muted">
            {dict.topBar.hours} ·{" "}
            <a href={`tel:${STORE_PHONE}`} className="text-white underline underline-offset-2">
              {formatPhone(STORE_PHONE)}
            </a>
          </span>
          <Suspense fallback={<LanguageSwitcherFallback locale={locale} />}>
            <LanguageSwitcher locale={locale} label={dict.nav.language} />
          </Suspense>
        </div>
      </div>
      <div className="border-b border-line">
        <div className="mx-auto grid max-w-[1360px] grid-cols-1 items-center gap-x-6 gap-y-3 px-4 py-4 sm:px-10 lg:grid-cols-[1fr_auto_1fr]">
          <nav
            aria-label={dict.nav.menu}
            className="order-3 flex flex-wrap gap-x-7 gap-y-2 text-sm font-medium lg:order-none"
          >
            <Suspense
              fallback={
                <Link href={catalogHref(locale)} className="hover:underline">
                  {dict.nav.catalog}
                </Link>
              }
            >
              <CategoryNav locale={locale} dict={dict} />
            </Suspense>
          </nav>
          <Link
            href={`/${locale}`}
            aria-label="Rise — на главную"
            className="justify-self-start pl-[0.22em] text-[28px] leading-none font-bold tracking-[0.22em] lg:justify-self-center"
          >
            RISE
          </Link>
          <div className="flex w-full min-w-0 items-center gap-2 lg:max-w-md lg:justify-self-end">
            <SearchBox
              locale={locale}
              labels={{
                placeholder: dict.search.placeholder,
                products: dict.search.products,
                categories: dict.search.categories,
                submit: dict.search.submit,
              }}
            />
            <HeaderActions />
          </div>
        </div>
      </div>
    </header>
  );
}
