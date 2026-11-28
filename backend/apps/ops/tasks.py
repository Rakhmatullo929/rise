from celery import shared_task


@shared_task
def run_checks() -> list[str]:
    from .alerts import run_checks as run

    return run()
