import { createApiClient } from '@rise/api-client';
import type { Locale } from '@rise/shared';

import { API_URL } from './config';
import { loadGuestToken, loadTokens, saveGuestToken, saveTokens } from './tokens';

/**
 * Клиент API приложения. Токен покупателя — в заголовке Authorization, токен гостя — в X-Guest-Token.
 * Новый токен гостя сервер присылает в ответе — запоминаем. На 401 — одна попытка обновить токен.
 */
let onSignedOut: (() => void) | null = null;
export const setSignedOutHandler = (handler: () => void) => {
  onSignedOut = handler;
};

let refreshing: Promise<boolean> | null = null;

async function refresh(): Promise<boolean> {
  const tokens = await loadTokens();
  if (!tokens) {
    return false;
  }
  refreshing ??= fetch(`${API_URL}/api/v1/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: tokens.refresh }),
  })
    .then(async response => {
      if (!response.ok) {
        await saveTokens(null);
        onSignedOut?.();
        return false;
      }
      const data = (await response.json()) as { access: string; refresh?: string };
      await saveTokens({ access: data.access, refresh: data.refresh ?? tokens.refresh });
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

const appFetch: typeof fetch = async (input, init) => {
  const request = new Request(input, init);
  const guest = await loadGuestToken();
  if (guest) {
    request.headers.set('X-Guest-Token', guest);
  }
  const retry = request.clone();
  let response = await fetch(request);
  if (response.status === 401 && !request.url.includes('/auth/') && (await refresh())) {
    const tokens = await loadTokens();
    retry.headers.set('Authorization', `Bearer ${tokens?.access}`);
    response = await fetch(retry);
  }
  const newGuest = response.headers.get('X-Guest-Token');
  if (newGuest && newGuest !== guest) {
    await saveGuestToken(newGuest);
  }
  return response;
};

export function makeApi(locale: Locale) {
  return createApiClient({
    baseUrl: API_URL,
    locale,
    fetch: appFetch,
    getAccessToken: async () => (await loadTokens())?.access,
  });
}

export type Api = ReturnType<typeof makeApi>;

/** Текст ошибки API: сообщение для известного кода или первое сообщение поля. */
export function errorText(error: unknown, messages: Record<string, string>): string {
  const body = (error ?? {}) as { error?: { code?: string; message?: string; fields?: Record<string, string[]> } };
  const code = body.error?.code ?? '';
  if (code === 'validation_error' && body.error?.fields) {
    const first = Object.values(body.error.fields).flat()[0];
    if (first) {
      return first;
    }
  }
  return messages[code] ?? body.error?.message ?? messages.unknown ?? 'Error';
}

/** Ссылки на файлы примерочной приходят относительными — дополняем адресом API. */
export const absolute = (url: string | null | undefined) =>
  url && url.startsWith('/') ? `${API_URL}${url}` : url ?? undefined;
