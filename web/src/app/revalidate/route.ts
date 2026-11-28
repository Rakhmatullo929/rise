import { revalidateTag } from "next/cache";
import { NextResponse, type NextRequest } from "next/server";

/**
 * Django вызывает этот адрес после изменений в админке: POST {"tags": ["catalog", "product:slug"]}.
 * Доступен только с секретом REVALIDATE_SECRET; снаружи Caddy сюда запросы не пропускает.
 */
export async function POST(request: NextRequest) {
  const secret =
    process.env.REVALIDATE_SECRET ?? (process.env.NODE_ENV === "development" ? "dev-revalidate" : undefined);
  if (!secret || request.headers.get("authorization") !== `Bearer ${secret}`) {
    return NextResponse.json({ error: "unauthorized" }, { status: 401 });
  }
  const body = (await request.json().catch(() => null)) as { tags?: unknown } | null;
  const tags = Array.isArray(body?.tags) ? body.tags.filter((tag): tag is string => typeof tag === "string") : [];
  for (const tag of tags) {
    // Следующий запрос получит свежие данные, а не устаревшую копию.
    revalidateTag(tag, { expire: 0 });
  }
  return NextResponse.json({ revalidated: tags });
}
