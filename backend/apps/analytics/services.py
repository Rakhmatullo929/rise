import logging

from django.utils import timezone

from .models import Event

logger = logging.getLogger(__name__)


def track(name: str, user=None, **fields) -> None:
    """Запись события никогда не ломает основной сценарий."""
    try:
        Event.objects.create(name=name, user=user if user and user.is_authenticated else None, **fields)
    except Exception:
        logger.exception("Событие %s не записано", name)


def track_purchase(order) -> None:
    """Покупка — с суммой и составом. Если покупатель примерял что-то из заказа за 30 дней — ещё и «после примерки»."""
    from apps.tryon.models import TryOnJob

    items = [
        {
            "sku": item.sku,
            "product": item.product_slug,
            "name": item.name,
            "price": item.price,
            "quantity": item.quantity,
        }
        for item in order.items.all()
    ]
    track(Event.Name.PURCHASE, order.user, order_number=order.number, value=order.total, items=items)
    if order.user_id is None:
        return
    since = timezone.now() - timezone.timedelta(days=30)
    tried = set(
        TryOnJob.objects.filter(user_id=order.user_id, status=TryOnJob.Status.DONE, created_at__gte=since).values_list(
            "variant__product__slug", flat=True
        )
    )
    matched = [item for item in items if item["product"] in tried]
    if matched:
        value = sum(item["price"] * item["quantity"] for item in matched)
        track(Event.Name.PURCHASE_AFTER_TRYON, order.user, order_number=order.number, value=value, items=matched)
