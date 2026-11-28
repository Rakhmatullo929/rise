import type { Metadata } from "next";
import { Suspense } from "react";

import { OrderView } from "@/components/orders/order-view";
import { getDictionary } from "@/lib/dictionaries";

export async function generateMetadata({
  params,
}: PageProps<"/[lang]/orders/[number]">): Promise<Metadata> {
  const [{ number }, dict] = await Promise.all([params, getDictionary()]);
  return {
    title: `${dict.orders.order} ${number} — Rise`,
    robots: { index: false },
  };
}

async function Order({
  params,
}: {
  params: PageProps<"/[lang]/orders/[number]">["params"];
}) {
  const { number } = await params;
  return <OrderView number={number} />;
}

export default function OrderPage({
  params,
}: PageProps<"/[lang]/orders/[number]">) {
  return (
    <main className="mx-auto w-full max-w-[1360px] px-4 pt-10 sm:px-10">
      <Suspense>
        <Order params={params} />
      </Suspense>
    </main>
  );
}
