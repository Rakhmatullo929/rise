import type { Metadata } from "next";
import { Suspense } from "react";

import { CatalogSkeleton, CatalogView } from "@/components/catalog/catalog-view";
import { getDictionary, getLocale } from "@/lib/dictionaries";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.catalog.title} — Rise` };
}

export default async function CatalogPage({ searchParams }: PageProps<"/[lang]/catalog">) {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  return (
    <main className="mx-auto w-full max-w-[1360px] px-4 pt-10 sm:px-10">
      <Suspense fallback={<CatalogSkeleton />}>
        <CatalogView locale={locale} dict={dict} searchParams={searchParams} />
      </Suspense>
    </main>
  );
}
