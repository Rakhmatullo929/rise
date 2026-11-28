import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { CatalogSkeleton, CatalogView, findCategory } from "@/components/catalog/catalog-view";
import { getCategories } from "@/lib/data";
import { getDictionary, getLocale } from "@/lib/dictionaries";

export async function generateMetadata({ params }: PageProps<"/[lang]/catalog/[category]">): Promise<Metadata> {
  const [{ category }, locale, dict] = await Promise.all([params, getLocale(), getDictionary()]);
  const found = findCategory(await getCategories(locale), category);
  if (!found) {
    notFound();
  }
  return { title: `${found.current.name ?? dict.catalog.title} — Rise` };
}

export default async function CategoryPage({ params, searchParams }: PageProps<"/[lang]/catalog/[category]">) {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  return (
    <main className="mx-auto w-full max-w-[1360px] px-4 pt-10 sm:px-10">
      <Suspense fallback={<CatalogSkeleton />}>
        <CatalogView
          locale={locale}
          dict={dict}
          searchParams={searchParams}
          categorySlug={params.then(({ category }) => category)}
        />
      </Suspense>
    </main>
  );
}
