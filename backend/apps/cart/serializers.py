from django.db import models
from rest_framework import serializers

from apps.catalog.serializers import StockLevel, stock_level
from apps.core.i18n import translate


class CartNotice(models.TextChoices):
    PRICE_UP = "price_up", "Цена выросла"
    PRICE_DOWN = "price_down", "Цена снизилась"
    QUANTITY_REDUCED = "quantity_reduced", "Количество уменьшено до остатка"
    UNAVAILABLE = "unavailable", "Нет в наличии"


class CartColorSerializer(serializers.Serializer):
    slug = serializers.CharField()
    name = serializers.CharField()
    hex = serializers.CharField()


class CartItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    variant_id = serializers.IntegerField()
    sku = serializers.CharField()
    product_slug = serializers.CharField()
    name = serializers.CharField()
    image = serializers.CharField(allow_null=True)
    color = CartColorSerializer()
    size = serializers.CharField(allow_null=True)
    quantity = serializers.IntegerField()
    max_quantity = serializers.IntegerField(help_text="Сколько можно заказать: остаток, но не больше 20")
    price = serializers.IntegerField()
    previous_price = serializers.IntegerField(allow_null=True, help_text="Цена при прошлом просмотре, если изменилась")
    line_total = serializers.IntegerField()
    stock_level = serializers.ChoiceField(choices=StockLevel.choices)
    notices = serializers.ListField(child=serializers.ChoiceField(choices=CartNotice.choices))


class CartSerializer(serializers.Serializer):
    items = CartItemSerializer(many=True)
    count = serializers.IntegerField(help_text="Штук в корзине, без недоступных позиций")
    subtotal = serializers.IntegerField(help_text="Сумма без доставки, сум")


class CartAddSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=20, default=1)


class CartQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=20)


def cart_data(items, notices) -> dict:
    from .services import MAX_QUANTITY

    rows = []
    count = subtotal = 0
    for item in items:
        variant = item.variant
        product = variant.product
        images = [image for image in product.images.all() if image.color_id in (variant.color_id, None)]
        available = "unavailable" not in notices.get(item.pk, [])
        price = variant.effective_price
        line_total = price * item.quantity if available else 0
        rows.append(
            {
                "id": item.pk,
                "variant_id": variant.pk,
                "sku": variant.sku,
                "product_slug": product.slug,
                "name": translate(product, "name"),
                "image": images[0].image.url if images else None,
                "color": {
                    "slug": variant.color.color.slug,
                    "name": translate(variant.color.color, "name"),
                    "hex": variant.color.color.hex,
                },
                "size": variant.size.value if variant.size else None,
                "quantity": item.quantity,
                "max_quantity": max(0, min(variant.stock, MAX_QUANTITY)),
                "price": price,
                "previous_price": getattr(item, "previous_price", None),
                "line_total": line_total,
                "stock_level": stock_level(variant.stock),
                "notices": notices.get(item.pk, []),
            }
        )
        if available:
            count += item.quantity
            subtotal += line_total
    return {"items": rows, "count": count, "subtotal": subtotal}
