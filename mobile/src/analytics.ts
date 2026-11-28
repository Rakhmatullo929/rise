import { API_URL } from './config';
import { loadTokens } from './tokens';
import { Platform } from 'react-native';

/** События воронки из приложения. Покупку и примерку записывает сервер. */
const SESSION = Math.random().toString(36).slice(2) + Date.now().toString(36);

export async function track(name: 'product_view' | 'add_to_cart' | 'begin_checkout', data: { product_slug?: string; value?: number } = {}) {
  const tokens = await loadTokens();
  void fetch(`${API_URL}/api/v1/analytics/events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(tokens ? { Authorization: `Bearer ${tokens.access}` } : {}) },
    body: JSON.stringify({ name, session_id: SESSION, platform: Platform.OS === 'ios' ? 'ios' : 'android', ...data }),
  }).catch(() => undefined);
}
