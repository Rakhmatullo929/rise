import type { Metadata } from "next";
import { Onest } from "next/font/google";

import { LOCALES } from "@rise/shared";

import { SiteFooter } from "@/components/site-footer";
import { SessionProvider } from "@/components/session/session-provider";
import { SiteHeader } from "@/components/site-header";
import { getDictionary, getLocale } from "@/lib/dictionaries";

import "../globals.css";

const onest = Onest({
  variable: "--font-onest",
  subsets: ["latin", "latin-ext", "cyrillic"],
  display: "swap",
});

export function generateStaticParams() {
  return LOCALES.map((lang) => ({ lang }));
}

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: dict.meta.title, description: dict.meta.description };
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const [locale, dict] = await Promise.all([getLocale(), getDictionary()]);
  return (
    <html lang={locale} className={`${onest.variable} antialiased`}>
      <body className="flex min-h-dvh flex-col">
        <SessionProvider locale={locale} dict={dict}>
          <SiteHeader />
          <div className="flex flex-1 flex-col">{children}</div>
          <SiteFooter />
        </SessionProvider>
      </body>
    </html>
  );
}
