/**
 * События воронки для своей аналитики. Покупку и примерку записывает сервер — здесь только то,
 * что видно лишь в браузере: просмотр товара, добавление в корзину, начало оформления.
 */
type ClientEvent = "product_view" | "add_to_cart" | "begin_checkout";

function sessionId(): string {
  try {
    let id = sessionStorage.getItem("rise_sid");
    if (!id) {
      id = Math.random().toString(36).slice(2) + Date.now().toString(36);
      sessionStorage.setItem("rise_sid", id);
    }
    return id;
  } catch {
    return "";
  }
}

export function track(name: ClientEvent, data: { product_slug?: string; value?: number } = {}) {
  if (typeof window === "undefined") {
    return;
  }
  void fetch("/api/v1/analytics/events", {
    method: "POST",
    keepalive: true,
    headers: { "Content-Type": "application/json", "X-Rise-Client": "web" },
    body: JSON.stringify({ name, session_id: sessionId(), platform: "web", ...data }),
  }).catch(() => undefined);
}
