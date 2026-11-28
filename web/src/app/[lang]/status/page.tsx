import { connection } from "next/server";
import { Suspense } from "react";

import type { Schemas } from "@rise/api-client";
import type { Locale } from "@rise/shared";

import { serverApi } from "@/lib/api";
import { getDictionary, getLocale, type Dictionary } from "@/lib/dictionaries";

type Health = Schemas["Health"];

async function loadHealth(locale: Locale): Promise<Health | null> {
  // Состояние сервиса считается на каждый запрос, а не при сборке.
  await connection();
  try {
    const { data, error } = await serverApi(locale).GET("/api/v1/health");
    // 200 — всё работает, 503 — тот же ответ с описанием сбоя.
    return data ?? error ?? null;
  } catch {
    return null;
  }
}

async function ApiStatus({ dict, locale }: { dict: Dictionary; locale: Locale }) {
  const health = await loadHealth(locale);

  if (!health) {
    return <p className="font-semibold text-brick">{dict.status.unreachable}</p>;
  }

  const services: { label: string; state: Health["services"]["database"] }[] = [
    { label: dict.status.database, state: health.services.database },
    { label: dict.status.cache, state: health.services.cache },
  ];

  return (
    <div className="flex flex-col">
      <p className={`text-xl font-semibold ${health.status === "ok" ? "" : "text-brick"}`}>
        {health.status === "ok" ? dict.status.ok : dict.status.degraded}
      </p>
      <dl className="mt-6 border-t border-line">
        <div className="flex justify-between gap-6 border-b border-line py-3.5">
          <dt className="text-graphite">{dict.status.version}</dt>
          <dd>{health.version}</dd>
        </div>
        {services.map((service) => (
          <div key={service.label} className="flex justify-between gap-6 border-b border-line py-3.5">
            <dt className="text-graphite">{service.label}</dt>
            <dd className={service.state === "ok" ? "" : "text-brick"}>
              {service.state === "ok" ? dict.status.serviceOk : dict.status.serviceError}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export default async function StatusPage() {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);

  return (
    <main className="mx-auto w-full max-w-xl flex-1 px-4 py-16 sm:px-10">
      <h1 className="mb-6 text-[32px] leading-9 font-semibold tracking-[-0.02em]">
        {dict.status.title}
      </h1>
      <Suspense fallback={<p className="text-graphite">{dict.status.checking}</p>}>
        <ApiStatus dict={dict} locale={locale} />
      </Suspense>
    </main>
  );
}
