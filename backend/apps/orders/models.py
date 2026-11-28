"""Заказ хранит снимок цен, адреса и состава на момент оформления: каталог может меняться дальше."""

from django.conf import settings
from django.db import models

from apps.catalog.models import Variant
from apps.delivery.models import DeliveryMethod, DeliveryZone
from apps.promo.models import PromoCode


class Order(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Создан"
        AWAITING_PAYMENT = "awaiting_payment", "Ожидает оплаты"
        PAID = "paid", "Оплачен"
        ASSEMBLING = "assembling", "Собирается"
        SHIPPED = "shipped", "Отправлен"
        DELIVERED = "delivered", "Доставлен"
        CANCELLED = "cancelled", "Отменён"
        RETURNED = "returned", "Возвращён"

    class PaymentMethod(models.TextChoices):
        ONLINE = "online", "Картой онлайн (Atmos)"
        CASH = "cash", "При получении"

    number = models.CharField("номер", max_length=20, unique=True, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="orders", verbose_name="покупатель"
    )
    status = models.CharField("статус", max_length=20, choices=Status.choices, db_index=True)
    payment_method = models.CharField("оплата", max_length=10, choices=PaymentMethod.choices)
    language = models.CharField("язык", max_length=2, default="ru")

    contact_name = models.CharField("имя", max_length=150)
    phone = models.CharField("телефон", max_length=16)

    delivery_method = models.ForeignKey(DeliveryMethod, on_delete=models.PROTECT, verbose_name="доставка")
    delivery_zone = models.ForeignKey(
        DeliveryZone, on_delete=models.PROTECT, null=True, blank=True, verbose_name="зона"
    )
    city = models.CharField("город или район", max_length=120, blank=True)
    street = models.CharField("улица", max_length=200, blank=True)
    house = models.CharField("дом", max_length=20, blank=True)
    apartment = models.CharField("квартира", max_length=20, blank=True)
    landmark = models.CharField("ориентир", max_length=200, blank=True)
    comment = models.CharField("комментарий", max_length=300, blank=True)

    promo = models.ForeignKey(PromoCode, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="промокод")
    subtotal = models.PositiveIntegerField("товары, сум")
    discount = models.PositiveIntegerField("скидка, сум", default=0)
    delivery_price = models.PositiveIntegerField("доставка, сум", default=0)
    total = models.PositiveIntegerField("итого, сум")
    paid_amount = models.PositiveIntegerField("оплачено, сум", default=0)
    refunded_amount = models.PositiveIntegerField("возвращено, сум", default=0)

    idempotency_key = models.UUIDField("ключ повтора", null=True, blank=True)
    created_at = models.DateTimeField("создан", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("изменён", auto_now=True)

    class Meta:
        verbose_name = "заказ"
        verbose_name_plural = "заказы"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "idempotency_key"], name="unique_order_idempotency_key"),
        ]

    def __str__(self) -> str:
        return self.number or f"Заказ #{self.pk}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.number:
            self.number = f"R{self.pk:06d}"
            super().save(update_fields=["number"])

    @property
    def address_line(self) -> str:
        parts = [self.city, self.street, self.house and f"д. {self.house}", self.apartment and f"кв. {self.apartment}"]
        return ", ".join(part for part in parts if part)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(Variant, on_delete=models.SET_NULL, null=True, verbose_name="вариант")
    product_slug = models.CharField(max_length=50)
    name = models.CharField("товар", max_length=200)
    sku = models.CharField("артикул", max_length=64)
    color = models.CharField("цвет", max_length=60)
    size = models.CharField("размер", max_length=12, blank=True)
    price = models.PositiveIntegerField("цена, сум")
    quantity = models.PositiveSmallIntegerField("количество")
    refunded_quantity = models.PositiveSmallIntegerField("возвращено, шт.", default=0)
    ikpu = models.CharField("ИКПУ", max_length=17, blank=True)
    package_code = models.CharField("код упаковки", max_length=20, blank=True)
    vat_percent = models.PositiveSmallIntegerField("НДС, %", default=12)

    class Meta:
        verbose_name = "позиция заказа"
        verbose_name_plural = "позиции заказа"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.name} × {self.quantity}"

    @property
    def line_total(self) -> int:
        return self.price * self.quantity


class OrderStatusLog(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField("было", max_length=20, blank=True)
    to_status = models.CharField("стало", max_length=20, choices=Order.Status.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="кто"
    )
    comment = models.CharField("комментарий", max_length=300, blank=True)
    created_at = models.DateTimeField("когда", auto_now_add=True)

    class Meta:
        verbose_name = "смена статуса"
        verbose_name_plural = "история статусов"
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.from_status or '—'} → {self.to_status}"


class Refund(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="refunds")
    amount = models.PositiveIntegerField("сумма, сум")
    reason = models.CharField("причина", max_length=300, blank=True)
    provider_reference = models.CharField("номер возврата у платёжной системы", max_length=64, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "возврат"
        verbose_name_plural = "возвраты"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"Возврат {self.amount} сум по {self.order}"


class RefundItem(models.Model):
    refund = models.ForeignKey(Refund, on_delete=models.CASCADE, related_name="items")
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        verbose_name = "позиция возврата"
        verbose_name_plural = "позиции возврата"

    def __str__(self) -> str:
        return f"{self.order_item} × {self.quantity}"
