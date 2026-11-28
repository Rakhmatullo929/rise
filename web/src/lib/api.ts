import { createApiClient } from "@rise/api-client";
import type { Locale } from "@rise/shared";

/** Клиент API для серверных компонентов: ходит в Django напрямую, минуя браузер. */
export function serverApi(locale: Locale) {
  return createApiClient({
    baseUrl: process.env.API_INTERNAL_URL ?? "http://localhost:8000",
    locale,
  });
}
