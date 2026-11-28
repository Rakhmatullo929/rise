import Link from "next/link";

import { getDictionary, getLocale } from "@/lib/dictionaries";

export default async function HomePage() {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);

  return (
    <main className="flex flex-1 flex-col">
      <section className="flex-1 bg-ink text-white">
        <div className="mx-auto flex max-w-[1360px] flex-col gap-7 px-4 py-18 sm:px-10 sm:py-24">
          <span className="text-xs font-medium tracking-[0.14em] text-kraft uppercase">
            {dict.home.eyebrow}
          </span>
          <h1 className="max-w-3xl text-[clamp(44px,5.3vw,76px)] leading-[0.96] font-semibold tracking-[-0.03em] uppercase">
            {dict.home.title}
          </h1>
          <p className="max-w-md text-lg text-on-ink-muted">{dict.home.lead}</p>
          <p className="max-w-md text-on-ink-muted">{dict.home.soon}</p>
          <Link
            href={`/${locale}/status`}
            className="inline-flex min-h-13 items-center self-start rounded-sm border border-muted px-7 font-semibold hover:border-white"
          >
            {dict.home.status}
          </Link>
        </div>
      </section>
    </main>
  );
}
