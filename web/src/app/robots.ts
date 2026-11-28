import type { MetadataRoute } from "next";
import { connection } from "next/server";

import { SITE_URL } from "@/lib/seo";

const PRIVATE = ["cart", "checkout", "account", "orders", "wishlist", "tryon", "search"];

export default async function robots(): Promise<MetadataRoute.Robots> {
  // Адрес сайта берётся из окружения сервера, а не из сборки.
  await connection();
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/api/", "/admin/", ...PRIVATE.map((path) => `/*/${path}`)],
    },
    sitemap: `${SITE_URL}/sitemap.xml`,
    host: SITE_URL,
  };
}
