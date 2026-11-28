import type { Metadata } from "next";

import { AccountView } from "@/components/account/account-view";
import { getDictionary } from "@/lib/dictionaries";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.account.title} — Rise`, robots: { index: false } };
}

export default async function AccountPage() {
  const dict = await getDictionary();
  return (
    <main className="mx-auto w-full max-w-3xl px-4 pt-10 sm:px-10">
      <h1 className="mb-8 text-[clamp(32px,4vw,44px)] leading-[1.1] font-semibold tracking-[-0.02em]">{dict.account.title}</h1>
      <AccountView />
    </main>
  );
}
