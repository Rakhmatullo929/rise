import { ViewTransition } from "react";

/**
 * Плавная смена страниц. Шаблон Next.js создаётся заново при каждом переходе — поэтому срабатывают
 * enter у новой страницы и exit у старой: старая быстро гаснет, новая проявляется с небольшим подъёмом.
 * Шапка закреплена (view-transition-name: site-header) и в анимации не участвует.
 */
export default function Template({ children }: { children: React.ReactNode }) {
  return (
    <ViewTransition enter="page-enter" exit="page-exit" default="none">
      <div className="flex flex-1 flex-col">{children}</div>
    </ViewTransition>
  );
}
