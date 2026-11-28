import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import type { Locale } from "@rise/shared";

import { getPage } from "@/lib/data";
import { getLocale } from "@/lib/dictionaries";
import { alternates, openGraph } from "@/lib/seo";
import { pageHref } from "@/lib/urls";

export async function generateMetadata({ params }: PageProps<"/[lang]/pages/[slug]">): Promise<Metadata> {
  const [{ slug }, locale] = await Promise.all([params, getLocale()]);
  const page = await getPage(locale, slug);
  if (!page) {
    notFound();
  }
  const title = `${page.title} — Rise`;
  return {
    title,
    alternates: alternates(locale, (item) => pageHref(item, slug)),
    openGraph: openGraph(locale, title, page.body.slice(0, 160)),
  };
}

/** Текст из админки: пустая строка — новый абзац, «## » — подзаголовок. */
function Body({ text }: { text: string }) {
  return text
    .split(/\n\s*\n/)
    .map((block) => block.trim())
    .filter(Boolean)
    .map((block, index) =>
      block.startsWith("## ") ? (
        <h2 key={index} className="mt-8 text-xl font-semibold">
          {block.slice(3)}
        </h2>
      ) : (
        <p key={index} className="mt-4 whitespace-pre-line">
          {block}
        </p>
      ),
    );
}

async function PageContent({ locale, params }: { locale: Locale; params: PageProps<"/[lang]/pages/[slug]">["params"] }) {
  const { slug } = await params;
  const page = await getPage(locale, slug);
  if (!page) {
    notFound();
  }
  return (
    <article>
      <h1 className="text-[clamp(32px,4vw,44px)] leading-[1.1] font-semibold tracking-[-0.02em]">{page.title}</h1>
      <Body text={page.body} />
    </article>
  );
}

export default async function StaticPage({ params }: PageProps<"/[lang]/pages/[slug]">) {
  const locale = await getLocale();
  return (
    <main className="mx-auto w-full max-w-2xl px-4 pt-12 sm:px-10">
      <Suspense fallback={<div className="h-12 w-64 bg-sand-light" />}>
        <PageContent locale={locale} params={params} />
      </Suspense>
    </main>
  );
}
