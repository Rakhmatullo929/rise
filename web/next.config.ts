import path from "node:path";

import type { NextConfig } from "next";

const monorepoRoot = path.join(__dirname, "..");
// Адрес Django для запросов с сервера Next.js и для /api в разработке.
// В проде /api обслуживает Caddy напрямую, до Next.js запрос не доходит.
const apiInternalUrl = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
// Откуда берутся фото товаров: тот же адрес, что MEDIA_URL в Django.
const mediaUrl = new URL(process.env.MEDIA_URL ?? "http://localhost:8000/media/");
const isDev = process.env.NODE_ENV !== "production";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  output: "standalone",
  outputFileTracingRoot: monorepoRoot,
  transpilePackages: ["@rise/api-client", "@rise/shared", "@rise/tokens"],
  images: {
    remotePatterns: [new URL(`${mediaUrl.origin}${mediaUrl.pathname}**`)],
    // В разработке фото отдаёт Django на localhost — оптимизатору нужен доступ к локальному адресу.
    // NEXT_IMAGE_ALLOW_LOCAL_IP=1 — то же для локальной проверки продакшен-сборки. На сервере не задавать.
    dangerouslyAllowLocalIP: isDev || process.env.NEXT_IMAGE_ALLOW_LOCAL_IP === "1",
    // В docker compose сайт не видит localhost бэкенда: там фото идут без оптимизации.
    unoptimized: process.env.NEXT_IMAGE_UNOPTIMIZED === "1",
  },
  turbopack: {
    root: monorepoRoot,
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiInternalUrl}/api/:path*` }];
  },
};

export default nextConfig;
