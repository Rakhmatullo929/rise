"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";

const TEXT = {
  ru: { title: "Что-то пошло не так", text: "Мы уже знаем об ошибке. Попробуйте ещё раз или вернитесь в каталог.", retry: "Попробовать ещё раз", back: "В каталог" },
  uz: { title: "Nimadir notoʻgʻri ketdi", text: "Xato haqida bilamiz. Yana urinib koʻring yoki katalogga qayting.", retry: "Qayta urinish", back: "Katalogga" },
  en: { title: "Something went wrong", text: "We already know about it. Try again or go back to the catalog.", retry: "Try again", back: "To catalog" },
};

export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  const segment = usePathname().split("/")[1];
  const lang = segment === "uz" || segment === "en" ? segment : "ru";
  const t = TEXT[lang];

  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main className="mx-auto flex w-full max-w-xl flex-col items-start gap-4 px-4 py-24 sm:px-10">
      <h1 className="text-[32px] leading-9 font-semibold tracking-[-0.02em]">{t.title}</h1>
      <p className="text-graphite">{t.text}</p>
      <div className="flex flex-wrap gap-3">
        <button type="button" onClick={() => retry()} className="min-h-12 rounded-sm bg-ink px-6 font-semibold text-white">
          {t.retry}
        </button>
        <Link href={`/${lang}/catalog`} className="inline-flex min-h-12 items-center rounded-sm border border-ink px-6 font-semibold">
          {t.back}
        </Link>
      </div>
    </main>
  );
}
