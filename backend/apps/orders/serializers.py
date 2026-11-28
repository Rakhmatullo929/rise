from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.i18n import translate
from apps.delivery.models import DeliveryMethod
from apps.delivery.services import delivery_price
from apps.promo.services import PromoError

from .models import Order, OrderItem
from .services import CUSTOMER_CANCELLABLE, Quote

# ── Запросы ────────────────────────────────────────────────────────────────


class QuoteRequestSerializer(serializers.Serializer):
    delivery_method = serializers.CharField(required=False, allow_blank=True)
    delivery_zone = serializers.IntegerField(required=False, allow_null=True)
    promo_code = serializers.CharField(required=False, allow_blank=True, max_length=40)


class OrderCreateSerializer(QuoteRequestSerializer):
    delivery_method = serializers.CharField()
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethod.choices)
    contact_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=16, help_text="Пусто — телефон аккаунта")
    city = serializers.CharField(required=False, allow_blank=True, max_length=120)
    street = serializers.CharField(required=False, allow_blank=True, max_length=200)
    house = serializers.CharField(required=False, allow_blank=True, max_length=20)
    apartment = serializers.CharField(required=False, allow_blank=True, max_length=20)
    landmark = serializers.CharField(required=False, allow_blank=True, max_length=200)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=300)
    expected_total = serializers.IntegerField(
        required=False, min_value=0, help_text="Итог, который видел покупатель. Если он изменился — ответ 409."
    )

    def validate_phone(self, value: str) -> str:
        if not value:
            return ""
        from apps.users.phone import normalize_phone

        return normalize_phone(value)


class RefundRequestSerializer(serializers.Serializer):
    items = serializers.DictField(child=serializers.IntegerField(min_value=1))


# ── Расчёт ─────────────────────────────────────────────────────────────────


class ZoneSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    price = serializers.IntegerField(help_text="Цена для текущей суммы заказа (0 — бесплатно)")


class DeliveryOptionSerializer(serializers.Serializer):
    code = serializers.CharField()
    kind = serializers.ChoiceField(choices=DeliveryMethod.Kind.choices)
    name = serializers.CharField()
    eta = serializers.CharField()
    price = serializers.IntegerField(allow_null=True, help_text="null — цена зависит от региона")
    free_from = serializers.IntegerField(allow_null=True)
    zones = ZoneSerializer(many=True)


class QuoteItemSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    product_slug = serializers.CharField()
    name = serializers.CharField()
    image = serializers.CharField(allow_null=True)
    color = serializers.CharField()
    size = serializers.CharField(allow_null=True)
    price = serializers.IntegerField()
    quantity = serializers.IntegerField()
    line_total = serializers.IntegerField()


class PromoStatusSerializer(serializers.Serializer):
    code = serializers.CharField()
    applied = serializers.BooleanField()
    error = serializers.ChoiceField(choices=PromoError.choices, allow_null=True)
    message = serializers.CharField(allow_blank=True)


class QuoteSerializer(serializers.Serializer):
    items = QuoteItemSerializer(many=True)
    unavailable_count = serializers.IntegerField(help_text="Позиции корзины, которых нет в наличии: в заказ не войдут")
    subtotal = serializers.IntegerField()
    discount = serializers.IntegerField()
    delivery_price = serializers.IntegerField()
    total = serializers.IntegerField()
    promo = PromoStatusSerializer(allow_null=True)
    delivery_methods = DeliveryOptionSerializer(many=True)
    phone_verified = serializers.BooleanField()


def first_image(product) -> str | None:
    images = sorted(product.images.all(), key=lambda image: (image.position, image.id))
    return images[0].image.url if images else None


def quote_data(quote: Quote, user, promo_code: str) -> dict:
    after_discount = quote.subtotal - quote.discount
    methods = []
    for method in quote.methods:
        zones = [z for z in method.zones.all() if z.is_active]
        methods.append(
            {
                "code": method.code,
                "kind": method.kind,
                "name": translate(method, "name"),
                "eta": translate(method, "eta"),
                "price": None if zones else delivery_price(method, None, after_discount),
                "free_from": method.free_from,
                "zones": [
                    {"id": z.pk, "name": translate(z, "name"), "price": delivery_price(method, z, after_discount)}
                    for z in zones
                ],
            }
        )
    promo = None
    if promo_code:
        promo = {
            "code": promo_code.strip().upper(),
            "applied": quote.promo is not None,
            "error": quote.promo_error.value if quote.promo_error else None,
            "message": quote.promo_error.label if quote.promo_error else "",
        }
    return {
        "items": [
            {
                "variant_id": line.variant.pk,
                "product_slug": line.variant.product.slug,
                "name": translate(line.variant.product, "name"),
                "image": first_image(line.variant.product),
                "color": translate(line.variant.color.color, "name"),
                "size": line.variant.size.value if line.variant.size else None,
                "price": line.price,
                "quantity": line.quantity,
                "line_total": line.total,
            }
            for line in quote.lines
        ],
        "unavailable_count": len(quote.unavailable),
        "subtotal": quote.subtotal,
        "discount": quote.discount,
        "delivery_price": quote.delivery_price,
        "total": quote.total,
        "promo": promo,
        "delivery_methods": methods,
        "phone_verified": bool(user.phone_verified_at),
    }


# ── Заказ ──────────────────────────────────────────────────────────────────


class OrderItemSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "variant_id",
            "product_slug",
            "name",
            "image",
            "sku",
            "color",
            "size",
            "price",
            "quantity",
            "refunded_quantity",
            "line_total",
        )
        read_only_fields = fields

    def get_image(self, obj) -> str | None:
        return first_image(obj.variant.product) if obj.variant else None


class OrderHistorySerializer(serializers.Serializer):
    status = serializers.ChoiceField(source="to_status", choices=Order.Status.choices)
    created_at = serializers.DateTimeField()


class OrderListSerializer(serializers.ModelSerializer):
    items_count = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ("number", "status", "payment_method", "total", "created_at", "items_count", "images")
        read_only_fields = fields

    def get_items_count(self, obj) -> int:
        return sum(item.quantity for item in obj.items.all())

    def get_images(self, obj) -> list[str]:
        urls = [first_image(item.variant.product) for item in obj.items.all() if item.variant]
        return [url for url in urls if url][:4]


class OrderDeliverySerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=DeliveryMethod.Kind.choices)
    name = serializers.CharField()
    zone = serializers.CharField(allow_null=True)
    address = serializers.CharField(allow_blank=True)
    landmark = serializers.CharField(allow_blank=True)


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    delivery = serializers.SerializerMethodField()
    history = serializers.SerializerMethodField()
    can_pay = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    promo_code = serializers.SerializerMethodField()

    class Meta(OrderListSerializer.Meta):
        fields = (
            *OrderListSerializer.Meta.fields,
            "contact_name",
            "phone",
            "comment",
            "subtotal",
            "discount",
            "promo_code",
            "delivery_price",
            "paid_amount",
            "refunded_amount",
            "items",
            "delivery",
            "history",
            "can_pay",
            "can_cancel",
        )
        read_only_fields = fields

    @extend_schema_field(OrderDeliverySerializer)
    def get_delivery(self, obj) -> dict:
        return {
            "kind": obj.delivery_method.kind,
            "name": translate(obj.delivery_method, "name"),
            "zone": translate(obj.delivery_zone, "name") if obj.delivery_zone else None,
            "address": obj.address_line,
            "landmark": obj.landmark,
        }

    @extend_schema_field(OrderHistorySerializer(many=True))
    def get_history(self, obj) -> list:
        seen, rows = set(), []
        for log in obj.history.all():
            if log.to_status not in seen:
                seen.add(log.to_status)
                rows.append(log)
        return OrderHistorySerializer(rows, many=True).data

    def get_can_pay(self, obj) -> bool:
        return obj.status == Order.Status.AWAITING_PAYMENT

    def get_can_cancel(self, obj) -> bool:
        return obj.status in CUSTOMER_CANCELLABLE

    def get_promo_code(self, obj) -> str | None:
        return obj.promo.code if obj.promo else None


class OrderCreatedSerializer(serializers.Serializer):
    order = OrderDetailSerializer()
    payment_url = serializers.URLField(allow_null=True, help_text="Куда отправить покупателя для оплаты картой")


class PaymentLinkSerializer(serializers.Serializer):
    payment_url = serializers.URLField()


class RepeatResultSerializer(serializers.Serializer):
    added = serializers.IntegerField(help_text="Сколько позиций добавлено в корзину")
    skipped = serializers.IntegerField(help_text="Сколько позиций нет в наличии")
