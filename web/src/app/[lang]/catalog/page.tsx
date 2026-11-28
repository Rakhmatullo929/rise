import type { Metadata } from "next";

import { CatalogSkeleton, CatalogView } from "@/components/catalog/catalog-view";
import { getDictionary, getLocale } from "@/lib/dictionaries";
import { alternates, openGraph } from "@/lib/seo";
import { catalogHref } from "@/lib/urls";
import { Reveal } from "@/components/reveal";

export async function generateMetadata(): Promise<Metadata> {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  const title = `${dict.catalog.title} — Rise`;
  return {
    title,
    alternates: alternates(locale, (item) => catalogHref(item)),
    openGraph: openGraph(locale, title, dict.meta.description),
  };
}

export default async function CatalogPage({ searchParams }: PageProps<"/[lang]/catalog">) {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  return (
    <main className="mx-auto w-full max-w-[1360px] px-4 pt-10 sm:px-10">
      <Reveal fallback={<CatalogSkeleton />}>
        <CatalogView locale={locale} dict={dict} searchParams={searchParams} />
      </Reveal>
    </main>
  );
}
