"""Проверка промокода. Использованием считается любой заказ с кодом, кроме отменённых."""

from django.db.models import TextChoices

from .models import PromoCode


class PromoError(TextChoices):
    NOT_FOUND = "not_found", "Такого промокода нет."
    EXPIRED = "expired", "Срок действия промокода истёк."
    MIN_SUBTOTAL = "min_subtotal", "Сумма заказа меньше минимальной для этого промокода."
    USED_UP = "used_up", "Промокод больше не действует."
    ALREADY_USED = "already_used", "Вы уже использовали этот промокод."


def check_promo(code: str, user, subtotal: int) -> tuple[PromoCode | None, PromoError | None]:
    from apps.orders.models import Order

    promo = PromoCode.objects.filter(code=code.strip().upper()).first()
    if promo is None or not promo.is_active:
        return None, PromoError.NOT_FOUND
    if not promo.is_current():
        return promo, PromoError.EXPIRED
    if subtotal < promo.min_subtotal:
        return promo, PromoError.MIN_SUBTOTAL
    uses = Order.objects.filter(promo=promo).exclude(status=Order.Status.CANCELLED)
    if promo.max_uses is not None and uses.count() >= promo.max_uses:
        return promo, PromoError.USED_UP
    if promo.once_per_customer and user is not None and user.is_authenticated and uses.filter(user=user).exists():
        return promo, PromoError.ALREADY_USED
    return promo, None
