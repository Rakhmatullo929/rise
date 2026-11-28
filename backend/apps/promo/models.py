from django.db import models
from django.utils import timezone


class PromoCode(models.Model):
    class Kind(models.TextChoices):
        PERCENT = "percent", "Процент"
        AMOUNT = "amount", "Сумма"

    code = models.CharField("код", max_length=40, unique=True, help_text="Регистр не важен: RISE10")
    kind = models.CharField("тип скидки", max_length=10, choices=Kind.choices, default=Kind.PERCENT)
    value = models.PositiveIntegerField("размер", help_text="Процент (1–90) или сумма в сумах")
    min_subtotal = models.PositiveIntegerField("минимальная сумма заказа, сум", default=0)
    valid_from = models.DateTimeField("действует с", null=True, blank=True)
    valid_to = models.DateTimeField("действует до", null=True, blank=True)
    max_uses = models.PositiveIntegerField("лимит использований", null=True, blank=True, help_text="Пусто — без лимита")
    once_per_customer = models.BooleanField("один раз на покупателя", default=True)
    is_active = models.BooleanField("активен", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "промокод"
        verbose_name_plural = "промокоды"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.code

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def discount_for(self, subtotal: int) -> int:
        if self.kind == self.Kind.PERCENT:
            return subtotal * min(self.value, 90) // 100
        return min(self.value, subtotal)

    def is_current(self) -> bool:
        now = timezone.now()
        return (
            self.is_active
            and (self.valid_from is None or self.valid_from <= now)
            and (self.valid_to is None or now <= self.valid_to)
        )
