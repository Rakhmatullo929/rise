import { createApiClient } from "@rise/api-client";
import type { Locale } from "@rise/shared";

/**
 * Клиент API для браузера. Токены лежат в httpOnly-cookie — JavaScript их не видит.
 * По открытым cookie rise_session и rise_access_exp клиент понимает, что покупатель вошёл,
 * и обновляет токен за 30 секунд до истечения. После 401 — одна попытка обновить и повторить.
 */

function readCookie(name: string): string | undefined {
  return document.cookie
    .split("; ")
    .find((part) => part.startsWith(`${name}=`))
    ?.split("=")[1];
}

export const hasSession = () => typeof document !== "undefined" && readCookie("rise_session") === "1";

let refreshing: Promise<boolean> | null = null;

export function refreshSession(): Promise<boolean> {
  refreshing ??= fetch("/api/v1/auth/refresh", {
    method: "POST",
    headers: { "X-Rise-Client": "web", "Content-Type": "application/json" },
    body: "{}",
  })
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

async function ensureFreshAccess() {
  if (!hasSession()) {
    return;
  }
  const exp = Number(readCookie("rise_access_exp") ?? 0);
  if (exp * 1000 - Date.now() < 30_000) {
    await refreshSession();
  }
}

const webFetch: typeof fetch = async (input, init) => {
  const request = new Request(input, init);
  request.headers.set("X-Rise-Client", "web");
  const isAuthCall = new URL(request.url, location.origin).pathname.startsWith("/api/v1/auth/");
  if (!isAuthCall) {
    await ensureFreshAccess();
  }
  const response = await fetch(request.clone());
  if (response.status === 401 && !isAuthCall && hasSession() && (await refreshSession())) {
    return fetch(request);
  }
  return response;
};

export const browserApi = (locale: Locale) => createApiClient({ baseUrl: "", locale, fetch: webFetch });

/** Текст ошибки API на языке сайта; если код неизвестен — сообщение сервера. */
export function apiErrorMessage(error: unknown, messages: Record<string, string>): string {
  const body = (error ?? {}) as { error?: { code?: string; message?: string; fields?: Record<string, string[]> } };
  const code = body.error?.code ?? "";
  if (code === "validation_error" && body.error?.fields) {
    const first = Object.values(body.error.fields).flat()[0];
    if (first) {
      return first;
    }
  }
  return messages[code] ?? body.error?.message ?? messages.unknown ?? "Error";
}
