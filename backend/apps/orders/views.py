import logging
import uuid

from django.core.cache import cache
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart.models import Cart
from apps.cart.services import add_item
from apps.catalog.models import ProductImage
from apps.payments.providers import PaymentError
from apps.payments.services import start_payment, sync_order_payments

from . import services
from .models import Order, OrderItem
from .serializers import (
    OrderCreatedSerializer,
    OrderCreateSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    PaymentLinkSerializer,
    QuoteRequestSerializer,
    QuoteSerializer,
    RepeatResultSerializer,
    quote_data,
)

logger = logging.getLogger(__name__)
TAGS = ["orders"]
IDEMPOTENCY = OpenApiParameter(
    "Idempotency-Key",
    str,
    OpenApiParameter.HEADER,
    description="UUID, один на попытку оформления. Повтор с тем же ключом вернёт уже созданный заказ.",
)


def orders_queryset(user):
    images = Prefetch("items__variant__product__images", queryset=ProductImage.objects.order_by("position", "id"))
    return (
        Order.objects.filter(user=user)
        .select_related("delivery_method", "delivery_zone", "promo")
        .prefetch_related(Prefetch("items", queryset=OrderItem.objects.select_related("variant__product")), images)
        .prefetch_related("history")
    )


def payment_url_or_none(order: Order) -> str | None:
    try:
        return start_payment(order).payment_url
    except PaymentError:
        logger.exception("Заказ %s: ссылка на оплату не создана", order.number)
        return None


class QuoteView(APIView):
    """Расчёт заказа по корзине: товары, скидка по промокоду, доставка, итог. Ничего не сохраняет."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(operation_id="checkout_quote", request=QuoteRequestSerializer, responses=QuoteSerializer, tags=TAGS)
    def post(self, request):
        data = QuoteRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        quote = services.build_quote(request.user, data.validated_data)
        return Response(quote_data(quote, request.user, data.validated_data.get("promo_code", "")))


@extend_schema_view(get=extend_schema(operation_id="orders_list", tags=TAGS))
class OrdersView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderListSerializer

    def get_queryset(self):
        return orders_queryset(self.request.user)

    @extend_schema(
        operation_id="orders_create",
        request=OrderCreateSerializer,
        parameters=[IDEMPOTENCY],
        responses={201: OrderCreatedSerializer, 200: OrderCreatedSerializer},
        tags=TAGS,
    )
    def post(self, request):
        raw_key = request.headers.get("Idempotency-Key")
        try:
            key = uuid.UUID(raw_key) if raw_key else None
        except ValueError as error:
            raise ValidationError({"idempotency_key": ["Ключ должен быть UUID."]}) from error
        data = OrderCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        order, created = services.place_order(request.user, data.validated_data, key)
        order = orders_queryset(request.user).get(pk=order.pk)
        url = payment_url_or_none(order) if order.status == Order.Status.AWAITING_PAYMENT else None
        body = {"order": OrderDetailSerializer(order).data, "payment_url": url}
        return Response(body, status=201 if created else 200)


class OrderMixin:
    permission_classes = [permissions.IsAuthenticated]

    def get_order(self, request, number: str) -> Order:
        return get_object_or_404(orders_queryset(request.user), number=number)


class OrderView(OrderMixin, APIView):
    """Заказ покупателя. Пока заказ ждёт оплаты, каждый просмотр (не чаще раза в 3 секунды) сверяет оплату."""

    @extend_schema(operation_id="orders_detail", responses=OrderDetailSerializer, tags=TAGS)
    def get(self, request, number: str):
        order = self.get_order(request, number)
        if order.status == Order.Status.AWAITING_PAYMENT and cache.add(f"order-sync:{order.pk}", 1, timeout=3):
            sync_order_payments(order)
            order = self.get_order(request, number)
        return Response(OrderDetailSerializer(order).data)


class OrderPayView(OrderMixin, APIView):
    @extend_schema(operation_id="orders_pay", request=None, responses=PaymentLinkSerializer, tags=TAGS)
    def post(self, request, number: str):
        order = self.get_order(request, number)
        try:
            payment = start_payment(order)
        except PaymentError as error:
            logger.exception("Заказ %s: ссылка на оплату не создана", order.number)
            raise services.StatusNotAllowed("Платёжная система не отвечает. Попробуйте через минуту.") from error
        return Response({"payment_url": payment.payment_url})


class OrderCancelView(OrderMixin, APIView):
    @extend_schema(operation_id="orders_cancel", request=None, responses=OrderDetailSerializer, tags=TAGS)
    def post(self, request, number: str):
        order = self.get_order(request, number)
        if order.status == Order.Status.AWAITING_PAYMENT:
            order = sync_order_payments(order)
        services.cancel_by_customer(order, request.user)
        return Response(OrderDetailSerializer(self.get_order(request, number)).data)


class OrderRepeatView(OrderMixin, APIView):
    """Кладёт в корзину то, что из заказа есть в наличии."""

    @extend_schema(operation_id="orders_repeat", request=None, responses=RepeatResultSerializer, tags=TAGS)
    def post(self, request, number: str):
        order = self.get_order(request, number)
        cart, _ = Cart.objects.get_or_create(user=request.user)
        added = skipped = 0
        for item in order.items.all():
            if item.variant is None:
                skipped += 1
                continue
            try:
                add_item(cart, item.variant, min(item.quantity, max(item.variant.stock, 1)))
                added += 1
            except ValidationError:
                skipped += 1
        return Response({"added": added, "skipped": skipped})
