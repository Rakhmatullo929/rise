from .models import DeliveryMethod, DeliveryZone


def delivery_price(method: DeliveryMethod, zone: DeliveryZone | None, amount: int) -> int:
    """Цена доставки для суммы товаров после скидки. Порог бесплатной доставки — у способа."""
    if method.free_from is not None and amount >= method.free_from:
        return 0
    return zone.price if zone else method.price


def active_methods() -> list[DeliveryMethod]:
    return list(DeliveryMethod.objects.filter(is_active=True).prefetch_related("zones"))
