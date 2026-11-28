"""Корзина: добавление в пределах остатка, пересчёт цен и остатков, слияние при входе."""

import uuid

from django.db import transaction
from django.db.models import Prefetch
from rest_framework.exceptions import ValidationError

from apps.catalog.models import ProductImage, Variant
from apps.core.guest import read_guest_token

from .models import Cart, CartItem

MAX_QUANTITY = 20


def find_cart(request) -> Cart | None:
    if request.user.is_authenticated:
        return Cart.objects.filter(user=request.user).first()
    token = read_guest_token(request)
    return Cart.objects.filter(guest_token=token).first() if token else None


def get_or_create_cart(request) -> tuple[Cart, uuid.UUID | None]:
    """Корзина текущего покупателя. Второе значение — новый токен гостя, если его пришлось создать."""
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
        return cart, None
    token = read_guest_token(request)
    if token:
        cart, _ = Cart.objects.get_or_create(guest_token=token)
        return cart, None
    token = uuid.uuid4()
    return Cart.objects.create(guest_token=token), token


def _sellable(variant: Variant) -> bool:
    return variant.product.is_published and variant.product.category.is_published


def add_item(cart: Cart, variant: Variant, quantity: int) -> CartItem:
    if not _sellable(variant):
        raise ValidationError({"variant": ["Этот товар сейчас не продаётся."]})
    item = cart.items.filter(variant=variant).first()
    wanted = (item.quantity if item else 0) + quantity
    return set_quantity(cart, variant, wanted, item=item)


def set_quantity(cart: Cart, variant: Variant, quantity: int, item: CartItem | None = None) -> CartItem:
    limit = min(variant.stock, MAX_QUANTITY)
    if variant.stock <= 0:
        raise ValidationError({"quantity": ["Этого размера нет в наличии."]})
    if quantity > limit:
        raise ValidationError({"quantity": [f"Можно заказать не больше {limit} шт."]})
    item = item or cart.items.filter(variant=variant).first()
    if item is None:
        return CartItem.objects.create(
            cart=cart, variant=variant, quantity=quantity, seen_price=variant.effective_price
        )
    item.quantity = quantity
    item.save(update_fields=["quantity"])
    return item


def cart_items(cart: Cart | None) -> list[CartItem]:
    if cart is None:
        return []
    return list(
        cart.items.select_related(
            "variant__product__category", "variant__color__color", "variant__size"
        ).prefetch_related(
            Prefetch("variant__product__images", queryset=ProductImage.objects.order_by("position", "id"))
        )
    )


def refresh(cart: Cart | None) -> tuple[list[CartItem], dict[int, list[str]]]:
    """Сверяет корзину с каталогом. Возвращает позиции и что изменилось с прошлого просмотра.

    Количество больше остатка уменьшается до остатка. Изменение цены показывается один раз:
    после показа корзина запоминает новую цену.
    """
    items = cart_items(cart)
    notices: dict[int, list[str]] = {}
    for item in items:
        variant = item.variant
        changes = []
        if not _sellable(variant) or variant.stock <= 0:
            changes.append("unavailable")
        elif item.quantity > variant.stock:
            item.quantity = variant.stock
            changes.append("quantity_reduced")
        if variant.effective_price != item.seen_price:
            changes.append("price_up" if variant.effective_price > item.seen_price else "price_down")
            item.previous_price = item.seen_price
            item.seen_price = variant.effective_price
        if changes:
            notices[item.pk] = changes
            item.save(update_fields=["quantity", "seen_price"])
    return items, notices


@transaction.atomic
def merge_guest_cart(guest_token: uuid.UUID | None, user) -> None:
    """После входа гостевая корзина переходит к покупателю; одинаковые позиции складываются в пределах остатка."""
    if not guest_token:
        return
    guest = Cart.objects.filter(guest_token=guest_token).first()
    if guest is None:
        return
    target, _ = Cart.objects.get_or_create(user=user)
    for item in guest.items.select_related("variant"):
        existing = target.items.filter(variant=item.variant).first()
        quantity = min((existing.quantity if existing else 0) + item.quantity, item.variant.stock, MAX_QUANTITY)
        if quantity <= 0:
            continue
        if existing:
            existing.quantity = quantity
            existing.save(update_fields=["quantity"])
        else:
            CartItem.objects.create(cart=target, variant=item.variant, quantity=quantity, seen_price=item.seen_price)
    guest.delete()
