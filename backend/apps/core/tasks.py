from celery import shared_task


@shared_task
def ping() -> str:
    """Проверка, что воркер Celery принимает задачи."""
    return "pong"


@shared_task(autoretry_for=(Exception,), retry_backoff=5, max_retries=3)
def revalidate_web(tags: list[str]) -> int:
    """Сбрасывает кеш страниц сайта по тегам. Без WEB_REVALIDATE_URL ничего не делает."""
    import httpx
    from django.conf import settings

    if not settings.WEB_REVALIDATE_URL:
        return 0
    response = httpx.post(
        settings.WEB_REVALIDATE_URL,
        json={"tags": tags},
        headers={"Authorization": f"Bearer {settings.WEB_REVALIDATE_SECRET}"},
        timeout=10,
    )
    response.raise_for_status()
    return len(tags)
