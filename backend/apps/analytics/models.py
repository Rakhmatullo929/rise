"""События воронки продаж. Храним у себя: без внешних счётчиков и передачи данных третьим сторонам."""

from django.conf import settings
from django.db import models


class Event(models.Model):
    class Name(models.TextChoices):
        PRODUCT_VIEW = "product_view", "Просмотр товара"
        ADD_TO_CART = "add_to_cart", "Добавление в корзину"
        BEGIN_CHECKOUT = "begin_checkout", "Начало оформления"
        PURCHASE = "purchase", "Покупка"
        TRYON_START = "tryon_start", "Начало примерки"
        TRYON_DONE = "tryon_done", "Готовая примерка"
        PURCHASE_AFTER_TRYON = "purchase_after_tryon", "Покупка после примерки"

    name = models.CharField("событие", max_length=24, choices=Name.choices, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    session_id = models.CharField("сессия", max_length=64, blank=True, db_index=True)
    platform = models.CharField("платформа", max_length=10, blank=True, help_text="web, ios, android")
    product_slug = models.CharField("товар", max_length=50, blank=True)
    order_number = models.CharField("заказ", max_length=20, blank=True)
    value = models.PositiveIntegerField("сумма, сум", default=0)
    items = models.JSONField("состав", default=list, blank=True)
    created_at = models.DateTimeField("когда", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "событие"
        verbose_name_plural = "события"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_name_display()} {self.created_at:%d.%m %H:%M}"
