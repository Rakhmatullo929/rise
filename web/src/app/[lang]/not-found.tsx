import Link from "next/link";

import { getDictionary, getLocale } from "@/lib/dictionaries";
import { catalogHref } from "@/lib/urls";

export default async function NotFound() {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  return (
    <main className="mx-auto flex w-full max-w-xl flex-col items-start gap-4 px-4 py-24 sm:px-10">
      <h1 className="text-[32px] leading-9 font-semibold tracking-[-0.02em]">{dict.notFound.title}</h1>
      <p className="text-graphite">{dict.notFound.text}</p>
      <Link href={catalogHref(locale)} className="inline-flex min-h-12 items-center rounded-sm bg-ink px-6 font-semibold text-white">
        {dict.notFound.back}
      </Link>
    </main>
  );
}
