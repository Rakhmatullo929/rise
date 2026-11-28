import type { Metadata } from "next";

import { CartView } from "@/components/cart-view";
import { getDictionary } from "@/lib/dictionaries";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.cart.title} — Rise`, robots: { index: false } };
}

export default async function CartPage() {
  const dict = await getDictionary();
  return (
    <main className="mx-auto w-full max-w-[1360px] px-4 pt-10 sm:px-10">
      <h1 className="mb-8 text-[clamp(32px,4vw,44px)] leading-[1.1] font-semibold tracking-[-0.02em]">{dict.cart.title}</h1>
      <CartView />
    </main>
  );
}
