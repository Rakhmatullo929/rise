import type { Metadata } from "next";
import { Suspense } from "react";

import { TryOnView } from "@/components/tryon/tryon-view";
import { getDictionary } from "@/lib/dictionaries";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.tryon.title} — Rise`, description: dict.tryon.intro, robots: { index: false } };
}

/** «Тёмная комната»: экран примерки чёрный, фото покупателя и результат — единственное светлое на нём. */
export default async function TryOnPage() {
  const dict = await getDictionary();
  return (
    <main className="bg-ink pb-16 text-white">
      <div className="mx-auto w-full max-w-[1360px] px-4 pt-10 sm:px-10">
        <h1 className="mb-8 text-[clamp(32px,4vw,44px)] leading-[1.1] font-semibold tracking-[-0.02em]">{dict.tryon.title}</h1>
        <Suspense>
          <TryOnView />
        </Suspense>
      </div>
    </main>
  );
}
