from celery import shared_task
from django.conf import settings


@shared_task(autoretry_for=(Exception,), retry_backoff=10, max_retries=3)
def notify_order(order_id: int, event: str) -> None:
    from .models import Order
    from .notifications import notify

    order = Order.objects.filter(pk=order_id).first()
    if order:
        notify(order, event)


@shared_task
def expire_unpaid_orders() -> int:
    from .services import expire_unpaid

    return expire_unpaid(settings.ORDER_PAYMENT_TIMEOUT_MINUTES)
