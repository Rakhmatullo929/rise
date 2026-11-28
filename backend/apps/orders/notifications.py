"""SMS покупателю о заказе и сообщение операторам в Telegram."""

import logging

import httpx
from django.conf import settings

from apps.core.sms import get_sms_provider

from .models import Order

logger = logging.getLogger(__name__)

SMS = {
    "created": {
        "ru": "Rise: заказ {number} принят, сумма {total} сум. Мы позвоним для подтверждения.",
        "uz": "Rise: {number} buyurtmangiz qabul qilindi, summa {total} soʻm. Tasdiqlash uchun qoʻngʻiroq qilamiz.",
        "en": "Rise: order {number} received, total {total} UZS. We will call to confirm.",
    },
    "paid": {
        "ru": "Rise: заказ {number} оплачен, {total} сум. Спасибо! Сообщим, когда отправим.",
        "uz": "Rise: {number} buyurtma toʻlandi, {total} soʻm. Rahmat! Joʻnatganimizda xabar beramiz.",
        "en": "Rise: order {number} is paid, {total} UZS. Thank you! We will let you know when it ships.",
    },
    "shipped": {
        "ru": "Rise: заказ {number} передан в доставку.",
        "uz": "Rise: {number} buyurtma yetkazib berishga topshirildi.",
        "en": "Rise: order {number} is on its way.",
    },
    "cancelled": {
        "ru": "Rise: заказ {number} отменён. Если вы оплатили его, деньги вернутся на карту.",
        "uz": "Rise: {number} buyurtma bekor qilindi. Toʻlov qilingan boʻlsa, pul kartaga qaytadi.",
        "en": "Rise: order {number} was cancelled. If you paid, the money will return to your card.",
    },
}


def money(amount: int) -> str:
    return f"{amount:,}".replace(",", " ")


def sms_text(order: Order, event: str) -> str:
    template = SMS[event].get(order.language) or SMS[event]["ru"]
    return template.format(number=order.number, total=money(order.total))


def operator_text(order: Order) -> str:
    lines = [
        f"Новый заказ {order.number} — {money(order.total)} сум, {order.get_payment_method_display()}",
        f"{order.contact_name}, {order.phone}",
        f"{order.delivery_method}" + (f" / {order.delivery_zone.name_ru}" if order.delivery_zone else ""),
    ]
    if order.address_line:
        lines.append(order.address_line)
    lines += [f"• {item.name} {item.size} × {item.quantity}" for item in order.items.all()]
    lines.append(f"{settings.API_PUBLIC_URL}/admin/orders/order/{order.pk}/change/")
    return "\n".join(lines)


PUSH_TITLE = {"ru": "Заказ {number}", "uz": "Buyurtma {number}", "en": "Order {number}"}


def notify(order: Order, event: str) -> None:
    if event in SMS:
        text = sms_text(order, event)
        get_sms_provider().send(order.phone, text)
        if order.user_id:
            from apps.devices import push

            title = PUSH_TITLE.get(order.language, PUSH_TITLE["ru"]).format(number=order.number)
            body = text.removeprefix("Rise: ")
            push.send(order.user, title, body, {"type": "order", "number": order.number})
    new_for_operators = (event == "created") or (event == "paid")
    if new_for_operators and settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_ORDERS_CHAT_ID:
        response = httpx.post(
            f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": settings.TELEGRAM_ORDERS_CHAT_ID, "text": operator_text(order)},
            timeout=10,
        )
        if response.status_code >= 400:
            logger.error("Telegram: заказ %s не отправлен операторам, HTTP %s", order.number, response.status_code)
