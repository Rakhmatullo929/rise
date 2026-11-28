"""Нагрузочная проверка каталога и оформления: ровный поток запросов, отчёт о задержках.

    uv run --directory backend python ../tools/loadtest/load.py --base http://localhost:8000 --rps 20 --seconds 60

Критерий ТЗ (этап 7): чтение каталога при 20 запросах в секунду — 95 % ответов быстрее 300 мс.
Запускать с другой машины против сервера, а не на самом сервере.
"""

import argparse
import asyncio
import random
import statistics
import time

import httpx

CATALOG = [
    "/api/v1/catalog/products?page=1",
    "/api/v1/catalog/products?category=clothing",
    "/api/v1/catalog/products?sort=price_asc",
    "/api/v1/catalog/filters",
    "/api/v1/catalog/categories",
    "/api/v1/content/home",
    "/api/v1/catalog/suggest?q=фут",
]


async def run(base: str, rps: int, seconds: int, paths: list[str]) -> list[tuple[float, int]]:
    results: list[tuple[float, int]] = []
    limits = httpx.Limits(max_connections=rps * 2)
    # X-Forwarded-For с разными адресами — как настоящие посетители за Caddy, без упора в лимит одного IP.
    async with httpx.AsyncClient(base_url=base, timeout=10, limits=limits) as client:

        async def one(path: str):
            started = time.perf_counter()
            headers = {"X-Forwarded-For": f"198.51.100.{random.randint(1, 250)}", "Accept-Language": "ru"}
            try:
                status = (await client.get(path, headers=headers)).status_code
            except httpx.HTTPError:
                status = 0
            results.append(((time.perf_counter() - started) * 1000, status))

        tasks = []
        start = time.perf_counter()
        for i in range(rps * seconds):
            await asyncio.sleep(max(0, start + i / rps - time.perf_counter()))
            tasks.append(asyncio.create_task(one(random.choice(paths))))
        await asyncio.gather(*tasks)
    return results


def report(name: str, results: list[tuple[float, int]]) -> bool:
    times = sorted(ms for ms, status in results if status == 200)
    errors = sum(1 for _, status in results if status != 200)
    if not times:
        print(f"{name}: нет успешных ответов, ошибок {errors}")
        return False
    p95 = times[int(len(times) * 0.95) - 1]
    print(
        f"{name}: запросов {len(results)}, ошибок {errors}, "
        f"медиана {statistics.median(times):.0f} мс, p95 {p95:.0f} мс, максимум {times[-1]:.0f} мс"
    )
    return p95 < 300 and errors == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:8000")
    parser.add_argument("--rps", type=int, default=20)
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    ok = report("Каталог", asyncio.run(run(args.base, args.rps, args.seconds, CATALOG)))
    print("Критерий выполнен" if ok else "Критерий НЕ выполнен: p95 ≥ 300 мс или есть ошибки")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
