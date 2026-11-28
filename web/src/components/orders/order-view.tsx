"use client";

import Image from "next/image";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import type { Schemas } from "@rise/api-client";
import { formatPrice } from "@rise/shared";

import { useSession } from "@/components/session/session-provider";
import { apiErrorMessage } from "@/lib/browser-api";
import { productHref } from "@/lib/urls";

type Order = Schemas["OrderDetail"];

const STEPS = [
  "created",
  "paid",
  "assembling",
  "shipped",
  "delivered",
] as const;
const POLL_MS = 3000;
const POLL_LIMIT = 20; // около минуты после возврата со страницы оплаты

export function formatDate(value: string, locale: string) {
  return new Intl.DateTimeFormat(locale === "uz" ? "uz-Latn" : locale, {
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function OrderView({ number }: { number: string }) {
  const { api, dict, locale, ready, user, openAuth, reloadCart } = useSession();
  const t = dict.orders;
  const from = useSearchParams().get("from");
  const [order, setOrder] = useState<Order | null>(null);
  const [missing, setMissing] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [polls, setPolls] = useState(0);

  const load = useCallback(async () => {
    const { data, response } = await api.GET("/api/v1/orders/{number}", {
      params: { path: { number } },
    });
    if (data) {
      setOrder(data);
    } else if (response.status === 404) {
      setMissing(true);
    }
    return data;
  }, [api, number]);

  useEffect(() => {
    if (user) {
      // Заказ грузится с сервера после того, как стало известно, кто вошёл.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      void load();
    }
  }, [user, load]);

  // После возврата со страницы оплаты ждём подтверждения от платёжной системы.
  useEffect(() => {
    if (
      from !== "payment" ||
      order?.status !== "awaiting_payment" ||
      polls >= POLL_LIMIT
    ) {
      return;
    }
    const timer = setTimeout(() => {
      setPolls((value) => value + 1);
      void load();
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [from, order?.status, polls, load]);

  if (!ready) {
    return <p className="text-graphite">{t.loading}</p>;
  }
  if (!user) {
    return (
      <div className="flex flex-col items-start gap-5">
        <p className="text-lg">{t.loginRequired}</p>
        <button
          type="button"
          onClick={() => openAuth("login")}
          className="h-13 rounded-sm bg-ink px-7 font-semibold text-white"
        >
          {dict.checkout.login}
        </button>
      </div>
    );
  }
  if (missing) {
    return <p className="text-lg">{t.notFound}</p>;
  }
  if (!order) {
    return <p className="text-graphite">{t.loading}</p>;
  }

  const pay = async () => {
    setBusy(true);
    const { data, error } = await api.POST("/api/v1/orders/{number}/pay", {
      params: { path: { number } },
    });
    if (data) {
      window.location.assign(data.payment_url);
      return;
    }
    setBusy(false);
    setMessage(apiErrorMessage(error, dict.errors));
  };

  const cancel = async () => {
    if (!window.confirm(t.cancelConfirm)) {
      return;
    }
    setBusy(true);
    const { data, error } = await api.POST("/api/v1/orders/{number}/cancel", {
      params: { path: { number } },
    });
    setBusy(false);
    if (data) {
      setOrder(data);
      setMessage("");
    } else {
      setMessage(apiErrorMessage(error, dict.errors));
    }
  };

  const repeat = async () => {
    setBusy(true);
    const { data, error } = await api.POST("/api/v1/orders/{number}/repeat", {
      params: { path: { number } },
    });
    setBusy(false);
    if (data) {
      void reloadCart();
      setMessage(
        t.repeated
          .replace("{added}", String(data.added))
          .replace("{skipped}", String(data.skipped)),
      );
    } else {
      setMessage(apiErrorMessage(error, dict.errors));
    }
  };

  const reached = new Set(order.history.map((item) => item.status));
  const closed = order.status === "cancelled" || order.status === "returned";
  const steps = STEPS.filter(
    (step) => step !== "paid" || order.payment_method === "online",
  );
  const waiting = from === "payment" && order.status === "awaiting_payment";

  let banner = "";
  if (from === "payment" && order.status === "paid") {
    banner = t.paidThanks;
  } else if (from === "checkout" && order.status === "created") {
    banner = t.thanks;
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-[clamp(28px,4vw,40px)] leading-[1.1] font-semibold tracking-[-0.02em]">
            {t.order} {order.number}
          </h1>
          <span className="text-graphite">
            {formatDate(order.created_at, locale)}
          </span>
        </div>
        <span
          className={`rounded-pill px-4 py-1.5 text-sm font-semibold ${closed ? "bg-line text-graphite" : "bg-ink text-white"}`}
        >
          {t.status[order.status]}
        </span>
      </div>

      {banner && (
        <p className="bg-sand-light p-5 text-lg font-medium">{banner}</p>
      )}

      {order.status === "awaiting_payment" && (
        <div
          className="flex flex-col items-start gap-3 border border-ink p-5"
          role="status"
        >
          <p>
            {waiting && polls < POLL_LIMIT
              ? t.payWaiting
              : from === "payment"
                ? t.payPending
                : t.payDeadline}
          </p>
          <button
            type="button"
            onClick={() => void pay()}
            disabled={busy}
            className="h-12 rounded-sm bg-ink px-7 font-semibold text-white disabled:opacity-50"
          >
            {t.pay} {formatPrice(order.total, locale)}
          </button>
        </div>
      )}

      {!closed && (
        <ol className="grid grid-cols-2 gap-3 sm:flex sm:gap-0">
          {steps.map((step) => {
            const done =
              reached.has(step) ||
              (step === "created" && reached.has("awaiting_payment"));
            return (
              <li key={step} className="flex flex-1 flex-col gap-2">
                <span className={`h-1 ${done ? "bg-ink" : "bg-line"}`} />
                <span
                  className={`text-[13px] ${done ? "font-medium" : "text-graphite"}`}
                >
                  {t.status[step]}
                </span>
              </li>
            );
          })}
        </ol>
      )}

      <div className="flex flex-wrap items-start gap-x-12 gap-y-8">
        <section className="min-w-0 flex-[3_1_480px]">
          <h2 className="mb-3 text-lg font-semibold">{t.items}</h2>
          <ul className="border-t border-line">
            {order.items.map((item) => (
              <li
                key={item.id}
                className="flex gap-4 border-b border-line py-4"
              >
                <Link
                  href={productHref(locale, item.product_slug)}
                  className="relative h-24 w-20 shrink-0 bg-sand"
                >
                  {item.image && (
                    <Image
                      src={item.image}
                      alt=""
                      fill
                      sizes="80px"
                      className="object-contain p-2"
                    />
                  )}
                </Link>
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <Link
                    href={productHref(locale, item.product_slug)}
                    className="font-medium hover:underline"
                  >
                    {item.name}
                  </Link>
                  <span className="text-[13px] text-graphite">
                    {item.color}
                    {item.size ? ` · ${item.size}` : ""} · {item.quantity} ×{" "}
                    {formatPrice(item.price, locale)}
                  </span>
                  {item.refunded_quantity > 0 && (
                    <span className="text-[13px] text-kraft-dark">
                      {t.refunded}: {item.refunded_quantity}
                    </span>
                  )}
                </div>
                <span className="font-medium">
                  {formatPrice(item.line_total, locale)}
                </span>
              </li>
            ))}
          </ul>
        </section>

        <aside className="flex min-w-0 flex-[2_1_300px] flex-col gap-5 bg-sand-light p-7">
          <div className="flex flex-col gap-1">
            <h3 className="text-sm text-graphite">{t.recipient}</h3>
            <p>
              {order.contact_name}, {order.phone}
            </p>
          </div>
          <div className="flex flex-col gap-1">
            <h3 className="text-sm text-graphite">{t.delivery}</h3>
            <p>
              {order.delivery.name}
              {order.delivery.zone ? ` — ${order.delivery.zone}` : ""}
            </p>
            {order.delivery.address && <p>{order.delivery.address}</p>}
          </div>
          <div className="flex flex-col gap-1">
            <h3 className="text-sm text-graphite">{t.payment}</h3>
            <p>{t.method[order.payment_method]}</p>
          </div>
          <dl className="flex flex-col gap-2 border-t border-line-strong pt-4">
            <div className="flex justify-between">
              <dt className="text-graphite">{t.subtotal}</dt>
              <dd>{formatPrice(order.subtotal, locale)}</dd>
            </div>
            {order.discount > 0 && (
              <div className="flex justify-between">
                <dt className="text-graphite">
                  {t.discount}
                  {order.promo_code ? ` (${order.promo_code})` : ""}
                </dt>
                <dd className="text-brick">
                  −{formatPrice(order.discount, locale)}
                </dd>
              </div>
            )}
            <div className="flex justify-between">
              <dt className="text-graphite">{t.delivery}</dt>
              <dd>
                {order.delivery_price === 0
                  ? dict.checkout.free
                  : formatPrice(order.delivery_price, locale)}
              </dd>
            </div>
            <div className="flex items-baseline justify-between border-t border-ink pt-3">
              <dt className="font-semibold">{t.total}</dt>
              <dd className="text-xl font-semibold">
                {formatPrice(order.total, locale)}
              </dd>
            </div>
            {order.refunded_amount > 0 && (
              <div className="flex justify-between text-sm">
                <dt className="text-graphite">{t.refunded}</dt>
                <dd>{formatPrice(order.refunded_amount, locale)}</dd>
              </div>
            )}
          </dl>
          <div className="flex flex-col gap-2">
            <button
              type="button"
              onClick={() => void repeat()}
              disabled={busy}
              className="h-12 rounded-sm border border-ink font-semibold disabled:opacity-50"
            >
              {t.repeat}
            </button>
            {order.can_cancel && (
              <button
                type="button"
                onClick={() => void cancel()}
                disabled={busy}
                className="h-11 text-sm text-graphite underline disabled:opacity-50"
              >
                {t.cancel}
              </button>
            )}
          </div>
          <p role="status" className="min-h-5 text-sm text-graphite">
            {message}
          </p>
        </aside>
      </div>

      <Link href={`/${locale}/orders`} className="self-start text-sm underline">
        {t.all}
      </Link>
    </div>
  );
}
