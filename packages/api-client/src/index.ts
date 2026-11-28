import createClient, { type Middleware } from "openapi-fetch";

import type { components, paths } from "./schema.ts";

export type { components, paths };
export type Schemas = components["schemas"];

export interface ApiClientOptions {
  /** Адрес бэкенда без /api/v1: «https://rise.luxury», «http://localhost:8000» или «» для того же домена. */
  baseUrl: string;
  /** Язык ответа: ru, uz или en. */
  locale?: string;
  /** Токен покупателя. Вызывается перед каждым запросом. */
  getAccessToken?: () => string | null | undefined | Promise<string | null | undefined>;
  fetch?: typeof globalThis.fetch;
}

export function createApiClient({ baseUrl, locale, getAccessToken, fetch }: ApiClientOptions) {
  const client = createClient<paths>({ baseUrl, fetch });

  const headers: Middleware = {
    async onRequest({ request }) {
      if (locale) {
        request.headers.set("Accept-Language", locale);
      }
      const token = await getAccessToken?.();
      if (token) {
        request.headers.set("Authorization", `Bearer ${token}`);
      }
      return request;
    },
  };
  client.use(headers);

  return client;
}

export type ApiClient = ReturnType<typeof createApiClient>;
