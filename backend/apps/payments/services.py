"""Платежи заказа: создание, проверка статуса у платёжной системы, возврат денег."""

import logging

from django.db import transaction
from django.utils import timezone

from apps.orders import services as orders
from apps.orders.models import Order, OrderItem, OrderStatusLog

from .models import Payment
from .providers import PaymentError, get_provider

logger = logging.getLogger(__name__)


def start_payment(order: Order) -> Payment:
    """Ссылка на оплату. Неоплаченный платёж с той же суммой используется повторно."""
    if order.status != Order.Status.AWAITING_PAYMENT:
        raise orders.StatusNotAllowed("Заказ не ждёт оплаты.")
    provider = get_provider()
    existing = order.payments.filter(provider=provider.code, status=Payment.Status.PENDING, amount=order.total).first()
    if existing and existing.payment_url:
        return existing
    created = provider.create(order)
    return Payment.objects.create(
        order=order,
        provider=provider.code,
        external_id=created.external_id,
        amount=order.total,
        payment_url=created.payment_url,
        raw=created.raw,
    )


def sync_payment(payment: Payment) -> Payment:
    """Спрашивает статус у платёжной системы и применяет его. Безопасно вызывать сколько угодно раз."""
    if payment.status != Payment.Status.PENDING:
        return payment
    checked = get_provider(payment.provider).check(payment)
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status != Payment.Status.PENDING:
            return payment
        payment.status = checked.status
        payment.raw = checked.raw
        payment.refund_id = checked.refund_id or payment.refund_id
        if checked.status == Payment.Status.SUCCEEDED:
            payment.paid_at = timezone.now()
        payment.save()
    if payment.status == Payment.Status.SUCCEEDED:
        order = orders.mark_paid(payment.order, payment.amount, payment.get_provider_display())
        if order.status == Order.Status.CANCELLED:
            _refund_late_payment(order, payment)
    return payment


def _refund_late_payment(order: Order, payment: Payment) -> None:
    """Оплата пришла после отмены заказа (товар уже вернулся на склад) — деньги возвращаем сразу."""
    try:
        get_provider(payment.provider).refund(payment, payment.amount, [], full=True)
        comment = f"Оплата пришла после отмены, {payment.amount} сум возвращены"
    except PaymentError:
        logger.exception("Не удалось вернуть оплату %s по отменённому заказу %s", payment.external_id, order.number)
        comment = f"Оплата пришла после отмены — верните {payment.amount} сум вручную"
    OrderStatusLog.objects.create(order=order, from_status=order.status, to_status=order.status, comment=comment)


def sync_order_payments(order: Order) -> Order:
    for payment in order.payments.filter(status=Payment.Status.PENDING):
        try:
            sync_payment(payment)
        except PaymentError:
            logger.exception("Не удалось проверить платёж %s", payment.external_id)
    order.refresh_from_db()
    return order


def refund_payment(order: Order, amount: int, items: list[tuple[OrderItem, int]], full: bool) -> str:
    payment = order.payments.filter(status=Payment.Status.SUCCEEDED).first()
    if payment is None:
        raise orders.StatusNotAllowed("У заказа нет подтверждённой оплаты.")
    return get_provider(payment.provider).refund(payment, amount, items, full)
