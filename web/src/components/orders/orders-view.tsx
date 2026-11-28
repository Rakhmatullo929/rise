"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";

import type { Schemas } from "@rise/api-client";
import { formatPrice } from "@rise/shared";

import { formatDate } from "@/components/orders/order-view";
import { useSession } from "@/components/session/session-provider";
import { plural } from "@/lib/plural";

type OrderRow = Schemas["OrderList"];

export function OrdersView() {
  const { api, dict, locale, ready, user, openAuth } = useSession();
  const t = dict.orders;
  const [orders, setOrders] = useState<OrderRow[] | null>(null);

  useEffect(() => {
    if (user) {
      void api
        .GET("/api/v1/orders", { params: { query: { page_size: 50 } } })
        .then(({ data }) => setOrders(data?.results ?? []));
    }
  }, [api, user]);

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
  if (!orders) {
    return <p className="text-graphite">{t.loading}</p>;
  }
  if (orders.length === 0) {
    return <p className="text-lg">{t.empty}</p>;
  }
  return (
    <ul className="border-t border-line">
      {orders.map((order) => (
        <li key={order.number} className="border-b border-line">
          <Link
            href={`/${locale}/orders/${order.number}`}
            className="flex flex-wrap items-center gap-x-6 gap-y-3 py-5 hover:bg-sand-light"
          >
            <span className="flex min-w-40 flex-col">
              <span className="font-semibold">
                {t.order} {order.number}
              </span>
              <span className="text-[13px] text-graphite">
                {formatDate(order.created_at, locale)}
              </span>
            </span>
            <span className="flex -space-x-3">
              {order.images.map((src) => (
                <span
                  key={src}
                  className="relative size-12 overflow-hidden rounded-full border-2 border-white bg-sand"
                >
                  <Image
                    src={src}
                    alt=""
                    fill
                    sizes="48px"
                    className="object-contain p-1"
                  />
                </span>
              ))}
            </span>
            <span className="text-[13px] text-graphite">
              {plural(locale, order.items_count, dict.cart.items)}
            </span>
            <span className="ml-auto flex items-center gap-4">
              <span className="text-sm">{t.status[order.status]}</span>
              <span className="font-semibold">
                {formatPrice(order.total, locale)}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
