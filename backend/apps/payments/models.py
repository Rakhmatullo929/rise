from django.db import models

from apps.orders.models import Order


class Payment(models.Model):
    class Provider(models.TextChoices):
        ATMOS = "atmos", "Atmos"
        FAKE = "fake", "Тестовая оплата"

    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает"
        SUCCEEDED = "succeeded", "Оплачен"
        FAILED = "failed", "Не прошёл"
        CANCELLED = "cancelled", "Отменён"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments")
    provider = models.CharField("платёжная система", max_length=10, choices=Provider.choices)
    external_id = models.CharField("номер транзакции", max_length=64)
    refund_id = models.CharField(
        "номер для возврата", max_length=64, blank=True, help_text="У Atmos — success_trans_id после оплаты"
    )
    amount = models.PositiveIntegerField("сумма, сум")
    status = models.CharField("статус", max_length=10, choices=Status.choices, default=Status.PENDING)
    payment_url = models.URLField("ссылка на оплату", max_length=500, blank=True)
    raw = models.JSONField("последний ответ платёжной системы", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "платёж"
        verbose_name_plural = "платежи"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["provider", "external_id"], name="unique_provider_transaction")]

    def __str__(self) -> str:
        return f"{self.get_provider_display()} {self.external_id}"
