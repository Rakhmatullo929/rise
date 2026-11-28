from celery import shared_task


@shared_task(acks_late=True, rate_limit="90/m")
def run_tryon(job_id: str) -> str | None:
    from .services import run_job

    job = run_job(job_id)
    return job.status if job else None


@shared_task
def purge_expired() -> int:
    from .services import purge_expired as purge

    return purge()
