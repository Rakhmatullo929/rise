import Link from "next/link";

import { formatPhone } from "@rise/shared";

import { STORE_PHONE } from "@/components/site-header";
import { getDictionary, getLocale } from "@/lib/dictionaries";
import { catalogHref, pageHref } from "@/lib/urls";

export async function SiteFooter() {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  const pages = [
    ["delivery", dict.footer.delivery],
    ["payment", dict.footer.payment],
    ["returns", dict.footer.returns],
    ["contacts", dict.footer.contacts],
  ] as const;

  return (
    <footer className="mt-24 bg-ink text-white">
      <div className="mx-auto flex max-w-[1360px] flex-col gap-10 px-4 pt-16 pb-7 sm:px-10">
        <div className="flex flex-wrap gap-x-12 gap-y-8">
          <div className="flex flex-[2_1_280px] flex-col gap-3.5">
            <span className="text-2xl leading-none font-bold tracking-[0.22em]">RISE</span>
            <p className="max-w-xs text-on-ink-muted">{dict.footer.about}</p>
          </div>
          <div className="flex flex-[1_1_160px] flex-col gap-2.5">
            <span className="text-xs tracking-[0.14em] text-on-ink-muted uppercase">{dict.nav.catalog}</span>
            <Link href={catalogHref(locale)} className="hover:underline">
              {dict.nav.all}
            </Link>
          </div>
          <div className="flex flex-[1_1_160px] flex-col gap-2.5">
            <span className="text-xs tracking-[0.14em] text-on-ink-muted uppercase">{dict.footer.customers}</span>
            {pages.map(([slug, label]) => (
              <Link key={slug} href={pageHref(locale, slug)} className="hover:underline">
                {label}
              </Link>
            ))}
          </div>
          <div className="flex flex-[1_1_200px] flex-col gap-2.5">
            <span className="text-xs tracking-[0.14em] text-on-ink-muted uppercase">{dict.footer.contacts}</span>
            <a href={`tel:${STORE_PHONE}`} className="hover:underline">
              {formatPhone(STORE_PHONE)}
            </a>
            <span>{dict.home.addressValue}</span>
            <a href="https://www.instagram.com/rise.bukhara/" className="hover:underline">
              Instagram: @rise.bukhara
            </a>
          </div>
        </div>
        <div className="flex flex-wrap justify-between gap-x-6 gap-y-2 border-t border-[#2A2826] pt-5 text-[13px] text-on-ink-muted">
          <span>© 2026 Rise</span>
          <span className="flex flex-wrap gap-x-6 gap-y-2">
            <Link href={pageHref(locale, "privacy")} className="hover:text-white">
              {dict.footer.privacy}
            </Link>
            <Link href={pageHref(locale, "offer")} className="hover:text-white">
              {dict.footer.offer}
            </Link>
          </span>
        </div>
      </div>
    </footer>
  );
}
