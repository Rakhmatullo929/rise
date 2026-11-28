"""Платёжные системы. Выбор — настройка PAYMENT_PROVIDER: fake (разработка) или atmos.

Провайдер умеет три вещи: создать платёж и дать ссылку на оплату, спросить статус платежа,
вернуть деньги. Статус «оплачен» заказ получает только по ответу на запрос статуса — ни возврат
покупателя на сайт, ни уведомление сами по себе заказ не оплачивают.
"""

import base64
import logging
import uuid
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
from django.conf import settings
from django.core.cache import cache

from apps.orders.models import Order, OrderItem

from .models import Payment

logger = logging.getLogger(__name__)


class PaymentError(Exception):
    """Платёжная система не ответила или отказала."""


@dataclass
class Created:
    external_id: str
    payment_url: str
    raw: dict


@dataclass
class Checked:
    status: str  # Payment.Status
    raw: dict
    refund_id: str = ""


def return_url(order: Order) -> str:
    return f"{settings.SITE_URL}/{order.language}/orders/{order.number}?from=payment"


def fiscal_items(order: Order, items: list[tuple[OrderItem, int]], amount: int) -> list[dict] | None:
    """Позиции чека для ОФД в тийинах. Скидка распределяется по позициям, доставка — отдельной строкой.

    Без ИКПУ у какого-то товара чек не собрать — тогда возвращаем None и платёж идёт без позиций.
    """
    if not items or any(not item.ikpu for item, _ in items):
        return None
    rows = []
    for item, qty in items:
        gross = item.price * qty
        share = order.discount * gross // order.subtotal if order.subtotal else 0
        details = [{"key": "quantity", "value": str(qty), "status": 0, "type": 0}]
        if item.package_code:
            details.append({"key": "package_code", "value": item.package_code, "status": 0, "type": 0})
        rows.append(
            {"ofd_code": item.ikpu, "name": item.name[:128], "amount": (gross - share) * 100, "details": details}
        )
    goods = sum(row["amount"] for row in rows)
    rest = amount * 100 - goods
    if rest > 0 and settings.ATMOS_DELIVERY_IKPU:
        rows.append(
            {
                "ofd_code": settings.ATMOS_DELIVERY_IKPU,
                "name": "Доставка",
                "amount": rest,
                "details": [{"key": "quantity", "value": "1", "status": 0, "type": 0}],
            }
        )
    elif rest != 0:
        rows[-1]["amount"] += rest  # копейки округления — на последнюю позицию
    return rows


class FakeProvider:
    """Разработка и стейдж без договора: страница «Оплатить / Отказаться» на нашем бэкенде."""

    code = Payment.Provider.FAKE

    def create(self, order: Order) -> Created:
        external_id = uuid.uuid4().hex
        url = f"{settings.API_PUBLIC_URL}/api/v1/payments/fake/{external_id}"
        return Created(external_id, url, {"result": "pending"})

    def check(self, payment: Payment) -> Checked:
        result = payment.raw.get("result", "pending")
        status = {"paid": Payment.Status.SUCCEEDED, "declined": Payment.Status.FAILED}.get(
            result, Payment.Status.PENDING
        )
        return Checked(status, payment.raw, refund_id=payment.external_id if result == "paid" else "")

    def refund(self, payment: Payment, amount: int, items, full: bool) -> str:
        return f"fake-refund-{uuid.uuid4().hex[:8]}"


# Коды статуса транзакции из документации Atmos.
ATMOS_STATUS = {
    4: Payment.Status.SUCCEEDED,
    5: Payment.Status.FAILED,
    6: Payment.Status.CANCELLED,
    7: Payment.Status.CANCELLED,
}


class AtmosProvider:
    """Atmos: создание транзакции + страница оплаты checkout.pays.uz, проверка через /merchant/pay/get."""

    code = Payment.Provider.ATMOS
    token_key = "atmos:token"  # noqa: S105 — ключ кеша, не секрет

    def _token(self) -> str:
        token = cache.get(self.token_key)
        if token:
            return token
        basic = base64.b64encode(f"{settings.ATMOS_CONSUMER_KEY}:{settings.ATMOS_CONSUMER_SECRET}".encode()).decode()
        response = httpx.post(
            f"{settings.ATMOS_API_BASE}/token",
            params={"grant_type": "client_credentials"},
            headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
            timeout=15,
        )
        if response.status_code != 200:
            raise PaymentError(f"Atmos: токен не получен, HTTP {response.status_code}")
        data = response.json()
        cache.set(self.token_key, data["access_token"], timeout=max(int(data.get("expires_in", 3600)) - 120, 60))
        return data["access_token"]

    def _post(self, path: str, body: dict) -> dict:
        for attempt in range(2):
            response = httpx.post(
                f"{settings.ATMOS_API_BASE}{path}",
                json={"store_id": settings.ATMOS_STORE_ID, **body},
                headers={"Authorization": f"Bearer {self._token()}"},
                timeout=20,
            )
            if response.status_code == 401 and attempt == 0:
                cache.delete(self.token_key)
                continue
            if response.status_code >= 400:
                raise PaymentError(f"Atmos {path}: HTTP {response.status_code} {response.text[:300]}")
            data = response.json()
            code = (data.get("result") or {}).get("code")
            if code and code != "OK":
                raise PaymentError(f"Atmos {path}: {code} {(data.get('result') or {}).get('description', '')}")
            return data
        raise PaymentError(f"Atmos {path}: нет доступа")

    def create(self, order: Order) -> Created:
        body = {"amount": order.total * 100, "account": order.number, "lang": order.language}
        if settings.ATMOS_TERMINAL_ID:
            body["terminal_id"] = settings.ATMOS_TERMINAL_ID
        items = fiscal_items(order, [(item, item.quantity) for item in order.items.all()], order.total)
        if items:
            body["ofd_items"] = items
        else:
            logger.warning("Заказ %s: у товаров нет ИКПУ, платёж без позиций чека", order.number)
        data = self._post("/merchant/pay/create", body)
        transaction_id = str(data["transaction_id"])
        query = urlencode(
            {"storeId": settings.ATMOS_STORE_ID, "transactionId": transaction_id, "redirectLink": return_url(order)}
        )
        return Created(transaction_id, f"{settings.ATMOS_CHECKOUT_URL}?{query}", data)

    def check(self, payment: Payment) -> Checked:
        data = self._post("/merchant/pay/get", {"transaction_id": int(payment.external_id)})
        tx = data.get("store_transaction") or {}
        code = tx.get("status_code", tx.get("status"))
        try:
            status = ATMOS_STATUS.get(int(code), Payment.Status.PENDING)
        except (TypeError, ValueError):
            status = Payment.Status.SUCCEEDED if tx.get("confirmed") else Payment.Status.PENDING
        if status == Payment.Status.SUCCEEDED and tx.get("amount") and int(tx["amount"]) != payment.amount * 100:
            logger.error("Atmos %s: сумма %s не совпадает с заказом", payment.external_id, tx["amount"])
            status = Payment.Status.FAILED
        return Checked(status, data, refund_id=str(tx.get("success_trans_id") or ""))

    def refund(self, payment: Payment, amount: int, items, full: bool) -> str:
        transaction_id = int(payment.refund_id or payment.external_id)
        if full:
            self._post("/merchant/pay/reverse", {"transaction_id": transaction_id, "reason": "Возврат по заказу"})
            return str(transaction_id)
        request_id = uuid.uuid4().hex
        created = self._post(
            "/merchant/pay/create-reverse-partial",
            {"transaction_id": transaction_id, "amount": amount * 100, "request_id": request_id, "lang": "ru"},
        )
        partial_id = created["transaction_partial_reverse_id"]
        self._post(
            "/merchant/pay/confirm-reverse-partial",
            {
                "transaction_id": transaction_id,
                "transaction_partial_reverse_id": partial_id,
                "ofd_items": fiscal_items(payment.order, items, amount) or [],
                "request_id": request_id,
                "lang": "ru",
            },
        )
        return str(partial_id)


def get_provider(code: str | None = None):
    code = code or settings.PAYMENT_PROVIDER
    return AtmosProvider() if code == Payment.Provider.ATMOS else FakeProvider()
