from celery import shared_task


@shared_task
def ping() -> str:
    """Проверка, что воркер Celery принимает задачи."""
    return "pong"
