import path from "node:path";

import type { NextConfig } from "next";

const monorepoRoot = path.join(__dirname, "..");
// Адрес Django для запросов с сервера Next.js и для /api в разработке.
// В проде /api обслуживает Caddy напрямую, до Next.js запрос не доходит.
const apiInternalUrl = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  output: "standalone",
  outputFileTracingRoot: monorepoRoot,
  transpilePackages: ["@rise/api-client", "@rise/shared", "@rise/tokens"],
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
