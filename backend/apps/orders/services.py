"""Оформление заказа, смена статусов, возвраты.

Все суммы считает сервер. Остаток списывается при создании заказа под блокировкой строк
(select_for_update), поэтому два покупателя не купят одну последнюю вещь. Остаток возвращается
при отмене и при возврате.
"""

import logging
import uuid
from dataclasses import dataclass, field

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.analytics.services import track_purchase
from apps.cart.models import CartItem
from apps.catalog.models import Variant
from apps.core.i18n import current_lang, translate
from apps.delivery.models import DeliveryMethod, DeliveryZone
from apps.delivery.services import active_methods, delivery_price
from apps.promo.models import PromoCode
from apps.promo.services import PromoError, check_promo

from .exceptions import CartEmpty, OutOfStock, PhoneRequired, StatusNotAllowed, TotalChanged
from .models import Order, OrderItem, OrderStatusLog, Refund, RefundItem

logger = logging.getLogger(__name__)
S = Order.Status

# Куда можно перевести заказ из каждого статуса. «Оплачен» ставит только проверка оплаты.
TRANSITIONS: dict[str, set[str]] = {
    S.CREATED: {S.ASSEMBLING, S.CANCELLED},
    S.AWAITING_PAYMENT: {S.PAID, S.CANCELLED},
    S.PAID: {S.ASSEMBLING, S.CANCELLED},
    S.ASSEMBLING: {S.SHIPPED, S.CANCELLED},
    S.SHIPPED: {S.DELIVERED, S.RETURNED},
    S.DELIVERED: {S.RETURNED},
    S.CANCELLED: set(),
    S.RETURNED: set(),
}
CUSTOMER_CANCELLABLE = {S.CREATED, S.AWAITING_PAYMENT, S.PAID}


@dataclass
class Line:
    variant: Variant
    quantity: int

    @property
    def price(self) -> int:
        return self.variant.effective_price

    @property
    def total(self) -> int:
        return self.price * self.quantity


@dataclass
class Quote:
    lines: list[Line]
    unavailable: list[CartItem]
    subtotal: int
    discount: int = 0
    delivery_price: int = 0
    total: int = 0
    promo: PromoCode | None = None
    promo_error: PromoError | None = None
    method: DeliveryMethod | None = None
    zone: DeliveryZone | None = None
    methods: list[DeliveryMethod] = field(default_factory=list)


def _sellable(variant: Variant) -> bool:
    return variant.product.is_published and variant.product.category.is_published and variant.stock > 0


def _cart_lines(user, lock: bool) -> tuple[list[Line], list[CartItem]]:
    items = list(
        CartItem.objects.filter(cart__user=user).select_related(
            "variant__product__category", "variant__color__color", "variant__size"
        )
    )
    if lock and items:
        # Блокируем варианты в одном порядке, чтобы параллельные заказы не ждали друг друга по кругу.
        locked = {
            v.pk: v
            for v in Variant.objects.select_for_update(of=("self",))
            .filter(pk__in=[i.variant_id for i in items])
            .order_by("pk")
        }
        for item in items:
            item.variant.stock = locked[item.variant_id].stock
    lines, unavailable = [], []
    for item in items:
        if not _sellable(item.variant):
            unavailable.append(item)
        elif lock and item.quantity > item.variant.stock:
            raise OutOfStock()
        else:
            lines.append(Line(item.variant, min(item.quantity, item.variant.stock)))
    return lines, unavailable


def _resolve_delivery(methods, code: str | None, zone_id: int | None):
    method = next((m for m in methods if m.code == code), None) if code else None
    if code and method is None:
        raise ValidationError({"delivery_method": ["Этот способ доставки недоступен."]})
    zones = [z for z in method.zones.all() if z.is_active] if method else []
    zone = next((z for z in zones if z.pk == zone_id), None) if zone_id else None
    if zone_id and zone is None:
        raise ValidationError({"delivery_zone": ["Выберите регион из списка."]})
    return method, zone, zones


def build_quote(user, data: dict, lock: bool = False) -> Quote:
    lines, unavailable = _cart_lines(user, lock)
    quote = Quote(lines=lines, unavailable=unavailable, subtotal=sum(line.total for line in lines))
    quote.methods = active_methods()

    code = (data.get("promo_code") or "").strip()
    if code:
        quote.promo, quote.promo_error = check_promo(code, user, quote.subtotal)
        if quote.promo and not quote.promo_error:
            quote.discount = quote.promo.discount_for(quote.subtotal)
        else:
            quote.promo = None

    quote.method, quote.zone, zones = _resolve_delivery(
        quote.methods, data.get("delivery_method"), data.get("delivery_zone")
    )
    if quote.method and (quote.zone or not zones):
        quote.delivery_price = delivery_price(quote.method, quote.zone, quote.subtotal - quote.discount)
    quote.total = quote.subtotal - quote.discount + quote.delivery_price
    return quote


def _validate_for_order(quote: Quote, data: dict) -> None:
    errors: dict[str, list[str]] = {}
    if quote.method is None:
        errors["delivery_method"] = ["Выберите способ доставки."]
    else:
        if any(z.is_active for z in quote.method.zones.all()) and quote.zone is None:
            errors["delivery_zone"] = ["Выберите регион."]
        if quote.method.kind == DeliveryMethod.Kind.COURIER:
            for name in ("city", "street", "house"):
                if not (data.get(name) or "").strip():
                    errors[name] = ["Заполните поле."]
    if quote.promo_error:
        errors["promo_code"] = [quote.promo_error.label]
    if errors:
        raise ValidationError(errors)


def log_status(order: Order, from_status: str, actor=None, comment: str = "") -> None:
    OrderStatusLog.objects.create(
        order=order, from_status=from_status, to_status=order.status, actor=actor, comment=comment
    )


def place_order(user, data: dict, idempotency_key: uuid.UUID | None) -> tuple[Order, bool]:
    """Создаёт заказ из корзины. Повтор с тем же ключом возвращает уже созданный заказ (второе значение — False)."""
    if not user.phone_verified_at:
        raise PhoneRequired()
    if idempotency_key:
        existing = Order.objects.filter(user=user, idempotency_key=idempotency_key).first()
        if existing:
            return existing, False
    try:
        order = _create_order(user, data, idempotency_key)
    except IntegrityError:
        # Тот же ключ пришёл двумя запросами одновременно — отдаём заказ, который успел создаться.
        existing = Order.objects.filter(user=user, idempotency_key=idempotency_key).first()
        if existing is None:
            raise
        return existing, False
    return order, True


@transaction.atomic
def _create_order(user, data: dict, idempotency_key) -> Order:
    quote = build_quote(user, data, lock=True)
    if not quote.lines:
        # Всё в корзине раскупили, пока покупатель оформлял, — говорим о наличии, а не о пустой корзине.
        raise OutOfStock() if quote.unavailable else CartEmpty()
    _validate_for_order(quote, data)
    expected = data.get("expected_total")
    if expected is not None and expected != quote.total:
        raise TotalChanged()

    online = data["payment_method"] == Order.PaymentMethod.ONLINE
    pickup = quote.method.kind == DeliveryMethod.Kind.PICKUP
    address = {name: "" if pickup else (data.get(name) or "").strip() for name in ("city", "street", "house")}
    address |= {name: "" if pickup else (data.get(name) or "").strip() for name in ("apartment", "landmark")}
    order = Order.objects.create(
        user=user,
        status=S.AWAITING_PAYMENT if online else S.CREATED,
        payment_method=data["payment_method"],
        language=current_lang(),
        contact_name=data["contact_name"].strip(),
        phone=data.get("phone") or user.phone,
        delivery_method=quote.method,
        delivery_zone=quote.zone,
        comment=(data.get("comment") or "").strip(),
        promo=quote.promo,
        subtotal=quote.subtotal,
        discount=quote.discount,
        delivery_price=quote.delivery_price,
        total=quote.total,
        idempotency_key=idempotency_key,
        **address,
    )
    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            variant=line.variant,
            product_slug=line.variant.product.slug,
            name=translate(line.variant.product, "name", "ru"),
            sku=line.variant.sku,
            color=translate(line.variant.color.color, "name", "ru"),
            size=line.variant.size.value if line.variant.size else "",
            price=line.price,
            quantity=line.quantity,
            ikpu=line.variant.product.ikpu,
            package_code=line.variant.product.package_code,
            vat_percent=line.variant.product.vat_percent,
        )
        for line in quote.lines
    )
    for line in quote.lines:
        Variant.objects.filter(pk=line.variant.pk).update(stock=F("stock") - line.quantity)
    log_status(order, "", user)
    CartItem.objects.filter(cart__user=user, variant__in=[line.variant for line in quote.lines]).delete()
    if not online:
        _notify_on_commit(order, "created")
        transaction.on_commit(lambda: track_purchase(order))
    return order


def _notify_on_commit(order: Order, event: str) -> None:
    from .tasks import notify_order

    transaction.on_commit(lambda: notify_order.delay(order.pk, event))


def _restock(order: Order) -> None:
    for item in order.items.select_for_update().filter(variant__isnull=False):
        left = item.quantity - item.refunded_quantity
        if left > 0:
            Variant.objects.filter(pk=item.variant_id).update(stock=F("stock") + left)


def _paid_left(order: Order) -> int:
    return order.paid_amount - order.refunded_amount


def _refund_money(order: Order, amount: int, items: list[tuple[OrderItem, int]], actor, reason: str) -> Refund:
    reference = ""
    if amount > 0 and order.payment_method == Order.PaymentMethod.ONLINE:
        from apps.payments.services import refund_payment

        reference = refund_payment(order, amount, items, full=amount == _paid_left(order))
    refund = Refund.objects.create(
        order=order, amount=amount, reason=reason, provider_reference=reference, created_by=actor
    )
    RefundItem.objects.bulk_create(RefundItem(refund=refund, order_item=item, quantity=qty) for item, qty in items)
    order.refunded_amount += amount
    return refund


@transaction.atomic
def change_status(order: Order, to: str, actor=None, comment: str = "", system: bool = False) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status == to:
        return order
    if to not in TRANSITIONS[order.status] or (to == S.PAID and not system):
        raise StatusNotAllowed(f"Нельзя перевести заказ из «{order.get_status_display()}» в «{S(to).label}».")
    previous = order.status
    if to in (S.CANCELLED, S.RETURNED):
        left = [
            (item, item.quantity - item.refunded_quantity)
            for item in order.items.all()
            if item.quantity > item.refunded_quantity
        ]
        _restock(order)
        if _paid_left(order) > 0:
            _refund_money(order, _paid_left(order), left, actor, comment or S(to).label)
        for item, qty in left:
            OrderItem.objects.filter(pk=item.pk).update(refunded_quantity=F("refunded_quantity") + qty)
    if to == S.DELIVERED and order.payment_method == Order.PaymentMethod.CASH:
        order.paid_amount = order.total
    order.status = to
    order.save(update_fields=["status", "paid_amount", "refunded_amount", "updated_at"])
    log_status(order, previous, actor, comment)
    if to in (S.SHIPPED, S.CANCELLED):
        _notify_on_commit(order, to)
    return order


def cancel_by_customer(order: Order, user) -> Order:
    if order.status not in CUSTOMER_CANCELLABLE:
        raise StatusNotAllowed("Заказ уже собирается — для отмены свяжитесь с магазином.")
    return change_status(order, S.CANCELLED, actor=user, comment="Отменён покупателем")


def item_refund_amount(order: Order, item: OrderItem, quantity: int) -> int:
    """Сумма за возвращаемые штуки с учётом доли скидки по промокоду."""
    gross = item.price * quantity
    share = order.discount * gross // order.subtotal if order.subtotal else 0
    return gross - share


@transaction.atomic
def refund_items(order: Order, quantities: dict[int, int], actor=None, reason: str = "") -> Refund:
    """Частичный возврат: по позициям и количеству. Если вернули всё — заказ становится «Возвращён»."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status not in (S.PAID, S.ASSEMBLING, S.SHIPPED, S.DELIVERED):
        raise StatusNotAllowed("Возврат возможен только по оплаченному или доставленному заказу.")
    items = {item.pk: item for item in order.items.select_for_update()}
    chosen: list[tuple[OrderItem, int]] = []
    for item_id, qty in quantities.items():
        item = items.get(item_id)
        if item is None or qty <= 0 or qty > item.quantity - item.refunded_quantity:
            raise ValidationError({"items": [f"Неверное количество для позиции {item_id}."]})
        chosen.append((item, qty))
    if not chosen:
        raise ValidationError({"items": ["Выберите, что возвращаем."]})

    all_back = all(
        item.quantity - item.refunded_quantity == dict((i.pk, q) for i, q in chosen).get(item.pk, 0)
        for item in items.values()
    )
    amount = _paid_left(order) if all_back else sum(item_refund_amount(order, i, q) for i, q in chosen)
    amount = min(amount, _paid_left(order))
    refund = _refund_money(order, amount, chosen, actor, reason)
    for item, qty in chosen:
        OrderItem.objects.filter(pk=item.pk).update(refunded_quantity=F("refunded_quantity") + qty)
        if item.variant_id:
            Variant.objects.filter(pk=item.variant_id).update(stock=F("stock") + qty)
    previous = order.status
    if all_back:
        order.status = S.RETURNED if previous in (S.SHIPPED, S.DELIVERED) else S.CANCELLED
    order.save(update_fields=["status", "refunded_amount", "updated_at"])
    comment = f"Возврат {amount:,} сум".replace(",", " ") + (f": {reason}" if reason else "")
    OrderStatusLog.objects.create(
        order=order, from_status=previous, to_status=order.status, actor=actor, comment=comment
    )
    return refund


@transaction.atomic
def mark_paid(order: Order, amount: int, source: str) -> Order:
    """Вызывается только после проверки оплаты у платёжной системы. Повторный вызов ничего не меняет."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != S.AWAITING_PAYMENT:
        return order
    order.paid_amount = amount
    order.status = S.PAID
    order.save(update_fields=["status", "paid_amount", "updated_at"])
    log_status(order, S.AWAITING_PAYMENT, comment=f"Оплата подтверждена: {source}")
    _notify_on_commit(order, "paid")
    transaction.on_commit(lambda: track_purchase(order))
    return order


def expire_unpaid(minutes: int) -> int:
    """Отменяет онлайн-заказы, не оплаченные за `minutes` минут. Перед отменой ещё раз спрашивает платёжную систему."""
    from apps.payments.services import sync_order_payments

    deadline = timezone.now() - timezone.timedelta(minutes=minutes)
    expired = 0
    for order in Order.objects.filter(status=S.AWAITING_PAYMENT, created_at__lt=deadline):
        try:
            if sync_order_payments(order).status == S.PAID:
                continue
            change_status(order, S.CANCELLED, comment=f"Не оплачен за {minutes} минут")
            expired += 1
        except Exception:
            logger.exception("Не удалось обработать неоплаченный заказ %s", order.number)
    return expired
