import type { Metadata } from "next";

import { CatalogSkeleton, CatalogView } from "@/components/catalog/catalog-view";
import { getDictionary, getLocale } from "@/lib/dictionaries";
import { Reveal } from "@/components/reveal";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.search.title} — Rise`, robots: { index: false } };
}

export default async function SearchPage({ searchParams }: PageProps<"/[lang]/search">) {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  return (
    <main className="mx-auto w-full max-w-[1360px] px-4 pt-10 sm:px-10">
      <Reveal fallback={<CatalogSkeleton />}>
        <CatalogView locale={locale} dict={dict} searchParams={searchParams} mode="search" />
      </Reveal>
    </main>
  );
}
