import { createApiClient } from "@rise/api-client";
import type { Locale } from "@rise/shared";

/** Клиент API для браузера: тот же домен, /api проксируется на Django. */
export const browserApi = (locale: Locale) => createApiClient({ baseUrl: "", locale });
