/* eslint-disable @next/next/no-img-element -- фото покупателя приходят по подписанным ссылкам и не проходят через оптимизатор */
"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import type { Schemas } from "@rise/api-client";
import { formatPrice } from "@rise/shared";

import { useSession } from "@/components/session/session-provider";
import { track } from "@/lib/analytics";
import { apiErrorMessage } from "@/lib/browser-api";
import { catalogHref, productHref } from "@/lib/urls";

type Product = Schemas["ProductDetail"];
type Photo = Schemas["Photo"];
type Job = Schemas["Job"];
type Quota = Schemas["Quota"];

const MAX_SIDE = 1536;
// Время вызывается только из обработчиков событий и таймеров, не во время отрисовки.
const stamp = () => Date.now();
const POLL_MS = 2000;

/** Уменьшает фото на устройстве до 1536 px и перекодирует в JPEG: быстрее загрузка, меньше трафика. */
async function shrink(file: File): Promise<Blob> {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
    return blob ?? file;
  } catch {
    return file;
  }
}

function Compare({ before, after, labels }: { before: string; after: string; labels: { before: string; after: string; compare: string } }) {
  const [split, setSplit] = useState(50);
  return (
    <div className="relative mx-auto aspect-[3/4] w-full max-w-[520px] overflow-hidden rounded-sm bg-ink-surface select-none">
      <img src={after} alt={labels.after} className="absolute inset-0 size-full object-contain" />
      <img src={before} alt={labels.before} className="absolute inset-0 size-full object-contain" style={{ clipPath: `inset(0 ${100 - split}% 0 0)` }} />
      <span className="absolute top-3 left-3 rounded-pill bg-ink/70 px-3 py-1 text-xs">{labels.before}</span>
      <span className="absolute top-3 right-3 rounded-pill bg-ink/70 px-3 py-1 text-xs">{labels.after}</span>
      <span className="pointer-events-none absolute inset-y-0 w-0.5 bg-white" style={{ left: `${split}%` }} aria-hidden />
      <input
        type="range"
        min={0}
        max={100}
        value={split}
        onChange={(event) => setSplit(Number(event.target.value))}
        aria-label={labels.compare}
        className="absolute inset-0 size-full cursor-ew-resize opacity-0"
      />
    </div>
  );
}

export function TryOnView() {
  const { api, dict, locale, ready, user, openAuth, reloadCart } = useSession();
  const t = dict.tryon;
  const params = useSearchParams();
  const slug = params.get("product");

  const [product, setProduct] = useState<Product | null>(null);
  const [colorSlug, setColorSlug] = useState(params.get("color") ?? "");
  const [size, setSize] = useState<string | null>(null);
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [photo, setPhoto] = useState<Photo | null>(null);
  const [consent, setConsent] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [job, setJob] = useState<Job | null>(null);
  const [startedAt, setStartedAt] = useState(0);
  const [now, setNow] = useState(0);
  const [looks, setLooks] = useState<Job[]>([]);
  const [quota, setQuota] = useState<Quota | null>(null);
  const [error, setError] = useState("");
  const [errorCode, setErrorCode] = useState("");
  const [notice, setNotice] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  const fail = useCallback(
    (apiError: unknown) => {
      const code = (apiError as { error?: { code?: string } })?.error?.code ?? "";
      setErrorCode(code);
      setError(apiErrorMessage(apiError, dict.errors));
    },
    [dict.errors],
  );

  const loadSide = useCallback(async () => {
    const [photoList, lookList, quotaInfo] = await Promise.all([
      api.GET("/api/v1/tryon/photos"),
      api.GET("/api/v1/tryon/looks"),
      api.GET("/api/v1/tryon/quota"),
    ]);
    const list = photoList.data ?? [];
    setPhotos(list);
    setPhoto((current) => current ?? list[0] ?? null);
    setLooks(lookList.data ?? []);
    setQuota(quotaInfo.data ?? null);
  }, [api]);

  useEffect(() => {
    if (!ready) {
      return;
    }
    // Данные примерочной личные — грузятся в браузере после того, как известно, кто зашёл.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadSide();
  }, [ready, user, loadSide]);

  useEffect(() => {
    if (!slug) {
      return;
    }
    void api.GET("/api/v1/catalog/products/{slug}", { params: { path: { slug } } }).then(({ data }) => {
      if (data) {
        setProduct(data);
        setColorSlug((current) => {
          const usable = data.colors.filter((c) => c.tryon_available);
          return usable.find((c) => c.slug === current)?.slug ?? usable[0]?.slug ?? data.colors[0]?.slug ?? "";
        });
      }
    });
  }, [api, slug]);

  // Опрос статуса, пока примерка идёт.
  const running = job?.status === "queued" || job?.status === "running";
  useEffect(() => {
    if (!running || !job) {
      return;
    }
    const timer = setTimeout(async () => {
      setNow(stamp());
      const { data } = await api.GET("/api/v1/tryon/jobs/{id}", { params: { path: { id: job.id } } });
      if (data) {
        setJob(data);
        if (data.status === "done") {
          void loadSide();
        }
      }
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [api, job, running, loadSide]);

  if (!ready) {
    return <p className="text-on-ink-muted">{dict.orders.loading}</p>;
  }

  const colors = product?.colors.filter((c) => c.tryon_available) ?? [];
  const variants = product?.variants.filter((v) => v.color === colorSlug) ?? [];
  const sizedVariant = variants.find((v) => v.size === size) ?? null;
  const tryVariant = sizedVariant ?? variants.find((v) => v.stock_level !== "out") ?? variants[0] ?? null;

  const onFile = async (file: File | undefined) => {
    // Сбрасываем выбор сразу: тот же файл можно выбрать снова, например после отметки согласия.
    if (fileInput.current) {
      fileInput.current.value = "";
    }
    if (!file) {
      return;
    }
    if (!consent) {
      setError(t.consentRequired);
      return;
    }
    setError("");
    setErrorCode("");
    setUploading(true);
    const blob = await shrink(file);
    const form = new FormData();
    form.append("image", blob, "photo.jpg");
    form.append("consent", "true");
    const { data, error: apiError } = await api.POST("/api/v1/tryon/photos", {
      body: form as unknown as Schemas["PhotoUploadRequest"],
      bodySerializer: (body) => body as unknown as FormData,
    });
    setUploading(false);
    if (data) {
      setPhoto(data);
      setPhotos((list) => [data, ...list]);
      setJob(null);
    } else {
      fail(apiError);
    }
  };

  const start = async (variantId?: number) => {
    const id = variantId ?? tryVariant?.id;
    if (!photo || !id) {
      return;
    }
    setError("");
    setErrorCode("");
    setNotice("");
    const startTime = stamp();
    setStartedAt(startTime);
    setNow(startTime);
    const { data, error: apiError } = await api.POST("/api/v1/tryon/jobs", { body: { photo_id: photo.id, variant_id: id } });
    if (data) {
      setJob(data);
      if (data.status === "done") {
        void loadSide();
      }
    } else {
      fail(apiError);
    }
  };

  const cancel = async () => {
    if (job) {
      await api.DELETE("/api/v1/tryon/jobs/{id}", { params: { path: { id: job.id } } });
      setJob(null);
      void loadSide();
    }
  };

  const deletePhoto = async (id: string) => {
    await api.DELETE("/api/v1/tryon/photos/{id}", { params: { path: { id } } });
    setPhoto(null);
    setJob(null);
    await loadSide();
  };

  const deleteLook = async (id: string) => {
    await api.DELETE("/api/v1/tryon/looks/{id}", { params: { path: { id } } });
    if (job?.id === id) {
      setJob(null);
    }
    await loadSide();
  };

  const addToCart = async () => {
    const variant = sizedVariant ?? (variants.length === 1 && !variants[0].size ? variants[0] : null);
    if (!variant) {
      setNotice(dict.product.chooseSize);
      return;
    }
    const { data, error: apiError } = await api.POST("/api/v1/cart/items", { body: { variant_id: variant.id, quantity: 1 } });
    if (data) {
      void reloadCart();
      setNotice(dict.cart.added);
      track("add_to_cart", { product_slug: product?.slug, value: variant.price });
    } else {
      setNotice(apiErrorMessage(apiError, dict.errors));
    }
  };

  const share = async (url: string) => {
    const blob = await (await fetch(url)).blob();
    const file = new File([blob], "rise-look.png", { type: blob.type });
    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: "Rise" });
    }
  };

  const elapsed = (now - startedAt) / 1000;
  const stage = elapsed < 3 ? t.stageQueued : elapsed < 10 ? t.stageFit : elapsed < 20 ? t.stageDetails : t.stageAlmost;
  const quotaText = quota
    ? (quota.period === "day" ? t.leftToday : t.left).replace("{left}", String(quota.left)).replace("{limit}", String(quota.limit))
    : "";
  const button = "h-12 rounded-sm px-6 font-semibold disabled:opacity-40";

  return (
    <div className="flex flex-col gap-12">
      <div className="flex flex-wrap items-start gap-x-10 gap-y-8">
        {/* Сцена: фото, ожидание или результат */}
        <section className="min-w-0 flex-[3_1_420px]" aria-live="polite">
          {job?.status === "done" && job.result_url ? (
            <Compare before={job.photo_url} after={job.result_url} labels={t} />
          ) : running ? (
            <div className="relative mx-auto aspect-[3/4] w-full max-w-[520px] overflow-hidden rounded-sm bg-ink-surface">
              {photo && <img src={photo.url} alt="" className="absolute inset-0 size-full object-contain opacity-40" />}
              <div className="absolute inset-x-0 bottom-0 flex flex-col items-center gap-4 p-8">
                <span className="h-1 w-full overflow-hidden rounded-pill bg-white/15">
                  <span className="block h-full bg-kraft transition-[width] duration-700" style={{ width: `${Math.min(95, 8 + elapsed * 3.5)}%` }} />
                </span>
                <p className="text-lg">{stage}</p>
                <button type="button" onClick={() => void cancel()} className="text-sm text-on-ink-muted underline">
                  {t.cancel}
                </button>
              </div>
            </div>
          ) : photo ? (
            <div className="relative mx-auto aspect-[3/4] w-full max-w-[520px] overflow-hidden rounded-sm bg-ink-surface">
              <img src={photo.url} alt="" className="absolute inset-0 size-full object-contain" />
            </div>
          ) : (
            <div className="mx-auto flex w-full max-w-[520px] flex-col gap-5 rounded-sm bg-ink-surface p-7">
              <p className="text-lg">{t.intro}</p>
              <div>
                <h2 className="mb-2 font-semibold">{t.tipsTitle}</h2>
                <ul className="flex list-disc flex-col gap-1 pl-5 text-on-ink-muted">
                  {t.tips.map((tip) => (
                    <li key={tip}>{tip}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {job?.status === "failed" && (
            <div className="mx-auto mt-4 flex max-w-[520px] flex-col items-start gap-3" role="alert">
              <p>{t.failed}</p>
              <button type="button" onClick={() => void start(job.variant_id ?? undefined)} className={`${button} bg-white text-ink`}>
                {t.retry}
              </button>
            </div>
          )}
        </section>

        {/* Панель: фото, вещь, действия */}
        <aside className="flex min-w-0 flex-[2_1_320px] flex-col gap-6 rounded-sm bg-ink-surface p-6">
          <div className="flex flex-col gap-3">
            <h2 className="font-semibold">{t.yourPhotos}</h2>
            {photos.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {photos.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setPhoto(item);
                      setJob(null);
                    }}
                    aria-pressed={photo?.id === item.id}
                    className={`relative h-20 w-15 overflow-hidden rounded-sm border-2 ${photo?.id === item.id ? "border-kraft" : "border-transparent"}`}
                  >
                    <img src={item.url} alt="" className="size-full object-cover" />
                  </button>
                ))}
              </div>
            )}
            <label className="flex items-start gap-3 text-sm text-on-ink-muted">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1 accent-kraft" />
              <span>{t.consent}</span>
            </label>
            <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" id="tryon-file" onChange={(e) => void onFile(e.target.files?.[0])} />
            <div className="flex flex-wrap items-center gap-3">
              <label htmlFor="tryon-file" className={`${button} inline-flex cursor-pointer items-center border border-white/40 ${uploading ? "pointer-events-none opacity-50" : ""}`}>
                {uploading ? t.uploading : photos.length ? t.newPhoto : t.upload}
              </label>
              {photo && (
                <button type="button" onClick={() => void deletePhoto(photo.id)} className="text-sm text-on-ink-muted underline">
                  {t.deletePhoto}
                </button>
              )}
            </div>
          </div>

          {product ? (
            <div className="flex flex-col gap-4 border-t border-white/15 pt-5">
              <div className="flex items-baseline justify-between gap-3">
                <Link href={productHref(locale, product.slug, colorSlug)} className="font-medium hover:underline">
                  {product.name}
                </Link>
                <span>{formatPrice(tryVariant?.price ?? product.price, locale)}</span>
              </div>
              {colors.length > 1 && (
                <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t.otherColor}>
                  {colors.map((c) => (
                    <button
                      key={c.slug}
                      type="button"
                      role="radio"
                      aria-checked={c.slug === colorSlug}
                      aria-label={c.name}
                      title={c.name}
                      onClick={() => {
                        setColorSlug(c.slug);
                        if (job?.status === "done" || job?.status === "failed") {
                          const next = product.variants.find((v) => v.color === c.slug && (v.size === size || !size));
                          if (next) {
                            void start(next.id);
                          }
                        }
                      }}
                      className={`size-9 rounded-full border-2 ${c.slug === colorSlug ? "border-kraft" : "border-white/30"}`}
                      style={{ background: c.hex }}
                    />
                  ))}
                </div>
              )}
              {product.sizes.length > 0 && (
                <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={dict.product.size}>
                  {product.sizes.map((value) => {
                    const variant = variants.find((v) => v.size === value);
                    const out = !variant || variant.stock_level === "out";
                    return (
                      <button
                        key={value}
                        type="button"
                        role="radio"
                        aria-checked={size === value}
                        disabled={out}
                        onClick={() => setSize(value)}
                        className={`h-10 min-w-12 rounded-sm border px-3 text-sm disabled:line-through disabled:opacity-40 ${size === value ? "border-white bg-white text-ink" : "border-white/30"}`}
                      >
                        {value}
                      </button>
                    );
                  })}
                </div>
              )}
              <div className="flex flex-wrap gap-2">
                <button type="button" disabled={!photo || running || !tryVariant || quota?.available === false} onClick={() => void start()} className={`${button} flex-1 bg-kraft text-ink`}>
                  {t.start}
                </button>
                <button type="button" onClick={() => void addToCart()} className={`${button} flex-1 bg-white text-ink`}>
                  {dict.product.addToCart}
                </button>
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-start gap-3 border-t border-white/15 pt-5">
              <p className="text-on-ink-muted">{t.chooseItem}</p>
              <Link href={catalogHref(locale)} className={`${button} inline-flex items-center bg-white text-ink`}>
                {t.toCatalog}
              </Link>
            </div>
          )}

          <div className="flex flex-col gap-2 text-sm">
            {quota && quota.reason !== "budget" && quota.reason !== "disabled" && <p className="text-on-ink-muted">{quotaText}</p>}
            {quota && (quota.reason === "budget" || quota.reason === "disabled") && <p>{t.unavailable}</p>}
            {error && (
              <p role="alert" className="text-kraft">
                {error}
              </p>
            )}
            {(errorCode === "quota_exceeded" || quota?.reason === "limit") && !user && (
              <button type="button" onClick={() => openAuth("register")} className="self-start underline">
                {t.loginForMore}
              </button>
            )}
            {notice && (
              <p role="status">
                {notice}
                {notice === dict.cart.added && (
                  <Link href={`/${locale}/cart`} className="ml-2 underline">
                    {dict.cart.open}
                  </Link>
                )}
              </p>
            )}
          </div>
        </aside>
      </div>

      <section className="flex flex-col gap-4">
        <h2 className="text-2xl font-semibold">{t.looks}</h2>
        {looks.length === 0 ? (
          <p className="text-on-ink-muted">{t.noLooks}</p>
        ) : (
          <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            {looks.map((look) => (
              <li key={look.id} className="flex flex-col gap-2">
                <button type="button" onClick={() => setJob(look)} className="relative aspect-[3/4] overflow-hidden rounded-sm bg-ink-surface">
                  {look.result_url && <img src={look.result_url} alt={look.product?.name ?? ""} className="size-full object-cover" />}
                </button>
                <span className="truncate text-sm">{look.product ? `${look.product.name} · ${look.product.color_name}` : ""}</span>
                <span className="flex gap-3 text-xs text-on-ink-muted">
                  {look.result_url && (
                    <a href={look.result_url} download="rise-look.png" className="underline">
                      {t.download}
                    </a>
                  )}
                  {look.result_url && typeof navigator !== "undefined" && "share" in navigator && (
                    <button type="button" onClick={() => void share(look.result_url as string)} className="underline">
                      {t.share}
                    </button>
                  )}
                  <button type="button" onClick={() => void deleteLook(look.id)} className="underline">
                    {t.delete}
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
