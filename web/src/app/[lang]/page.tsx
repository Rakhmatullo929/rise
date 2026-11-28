import Image from "next/image";
import Link from "next/link";
import { connection } from "next/server";

import { formatPhone, type Locale } from "@rise/shared";

import { Price } from "@/components/price";
import { GridSkeleton, ProductCard, ProductGrid } from "@/components/product-card";
import { STORE_PHONE } from "@/components/site-header";
import { getHome } from "@/lib/data";
import { getDictionary, getLocale, type Dictionary } from "@/lib/dictionaries";
import { catalogHref, localizeLink, productHref } from "@/lib/urls";
import { Reveal } from "@/components/reveal";

const TILE_TONES = ["bg-sand", "bg-ink text-white", "bg-beige"];

function SectionHeader({ title, href, link }: { title: string; href: string; link: string }) {
  return (
    <div className="mb-8 flex items-baseline justify-between gap-4">
      <h2 className="text-[32px] leading-9 font-semibold tracking-[-0.02em]">{title}</h2>
      <Link href={href} className="border-b border-ink font-medium">
        {link}
      </Link>
    </div>
  );
}

async function HomeContent({ locale, dict }: { locale: Locale; dict: Dictionary }) {
  await connection();
  const home = await getHome(locale);
  const banner = home.banners[0];
  const labels = { new: dict.card.new, outOfStock: dict.card.outOfStock };

  return (
    <>
      <section className="bg-ink text-white">
        <div className="mx-auto flex max-w-[1360px] flex-wrap px-4 sm:px-10">
          <div className="flex min-h-[520px] flex-[1_1_480px] flex-col justify-between gap-10 py-16 lg:min-h-[640px]">
            <span className="text-xs font-medium tracking-[0.14em] text-kraft uppercase">
              {banner?.eyebrow || dict.home.eyebrow}
            </span>
            <div className="flex flex-col gap-7">
              <h1 className="text-[clamp(44px,5.3vw,76px)] leading-[0.96] font-semibold tracking-[-0.03em] uppercase">
                {banner?.title || dict.home.title}
              </h1>
              <p className="max-w-md text-lg text-on-ink-muted">{banner?.subtitle || dict.home.lead}</p>
              <Link
                href={banner?.link ? localizeLink(locale, banner.link) : catalogHref(locale)}
                className="inline-flex min-h-13 items-center self-start rounded-sm bg-white px-7 font-semibold text-ink"
              >
                {dict.home.cta}
              </Link>
            </div>
            <span className="text-xs tracking-[0.14em] text-on-ink-muted uppercase">Est. 2026 · Bukhara</span>
          </div>
          {banner?.product && (
            <Link
              href={productHref(locale, banner.product.slug)}
              className="relative -mx-4 flex min-h-[420px] flex-[1_1_480px] flex-col justify-end bg-sand p-8 text-ink sm:mx-0"
            >
              {banner.product.image && (
                <Image
                  src={banner.product.image}
                  alt={banner.product.name}
                  fill
                  preload
                  sizes="(max-width: 1024px) 100vw, 50vw"
                  className="object-contain p-[14%]"
                />
              )}
              <span className="relative flex flex-col">
                <span className="text-lg font-semibold">{banner.product.name}</span>
                <Price price={banner.product.price} oldPrice={banner.product.old_price} locale={locale} />
              </span>
            </Link>
          )}
        </div>
      </section>

      <section className="mx-auto w-full max-w-[1360px] px-4 pt-24 sm:px-10">
        <SectionHeader title={dict.home.categories} href={catalogHref(locale)} link={dict.home.allCatalog} />
        <div className="grid gap-6 sm:grid-cols-3">
          {home.categories.map((category, index) => (
            <Link
              key={category.slug}
              href={catalogHref(locale, category.slug)}
              className={`flex h-56 flex-col justify-between p-6 sm:h-72 ${TILE_TONES[index % TILE_TONES.length]}`}
            >
              <span className="text-xs tracking-[0.14em] uppercase opacity-70">0{index + 1}</span>
              <span className="flex items-center justify-between text-[22px] font-semibold">
                {category.name}
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                  <path d="M5 12h14M13 6l6 6-6 6" />
                </svg>
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section className="mx-auto w-full max-w-[1360px] px-4 pt-24 sm:px-10">
        <SectionHeader title={dict.home.newArrivals} href={catalogHref(locale)} link={dict.home.allNew} />
        <ProductGrid>
          {home.new_arrivals.map((product) => (
            <ProductCard key={product.slug} product={product} locale={locale} labels={labels} />
          ))}
        </ProductGrid>
      </section>

      {home.collections.map((collection) => (
        <section key={collection.slug} className="mx-auto w-full max-w-[1360px] px-4 pt-24 sm:px-10">
          <h2 className="mb-8 text-[32px] leading-9 font-semibold tracking-[-0.02em]">{collection.name}</h2>
          <ProductGrid>
            {collection.products.map((product) => (
              <ProductCard key={product.slug} product={product} locale={locale} labels={labels} />
            ))}
          </ProductGrid>
        </section>
      ))}
    </>
  );
}

function HomeSkeleton() {
  return (
    <>
      <div className="min-h-[640px] bg-ink" />
      <div className="mx-auto w-full max-w-[1360px] px-4 pt-24 sm:px-10">
        <GridSkeleton count={4} />
      </div>
    </>
  );
}

export default async function HomePage() {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);

  return (
    <main>
      <Reveal fallback={<HomeSkeleton />}>
        <HomeContent locale={locale} dict={dict} />
      </Reveal>

      <section className="mx-auto flex w-full max-w-[1360px] flex-wrap gap-x-12 gap-y-8 px-4 pt-24 sm:px-10">
        <div className="flex flex-[1_1_420px] flex-col gap-5">
          <span className="text-xs font-medium tracking-[0.14em] text-kraft-dark uppercase">{dict.home.store}</span>
          <h2 className="text-[32px] leading-9 font-semibold tracking-[-0.02em]">{dict.home.storeTitle}</h2>
          <dl className="border-t border-line">
            {[
              [dict.home.address, dict.home.addressValue],
              [dict.home.hoursLabel, dict.home.hoursValue],
              [dict.home.phoneLabel, formatPhone(STORE_PHONE)],
            ].map(([term, value]) => (
              <div key={term} className="flex gap-6 border-b border-line py-3.5">
                <dt className="w-24 shrink-0 text-graphite">{term}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap gap-3">
            <a href={`tel:${STORE_PHONE}`} className="inline-flex min-h-12 items-center rounded-sm bg-ink px-6 font-semibold text-white">
              {dict.home.call}
            </a>
            <a
              href="https://www.instagram.com/rise.bukhara/"
              className="inline-flex min-h-12 items-center rounded-sm border border-ink px-6 font-semibold"
            >
              Instagram
            </a>
          </div>
        </div>
        <div className="flex min-h-72 flex-[1_1_520px] items-center justify-center border border-dashed border-kraft bg-sand-light text-xs tracking-[0.14em] text-graphite uppercase">
          {dict.home.addressValue}
        </div>
      </section>
    </main>
  );
}
