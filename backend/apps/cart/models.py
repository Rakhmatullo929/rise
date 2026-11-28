from django.conf import settings
from django.db import models

from apps.catalog.models import Variant


class Cart(models.Model):
    """Корзина покупателя или гостя. Ровно одно из полей user и guest_token заполнено."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="cart"
    )
    guest_token = models.UUIDField(null=True, blank=True, unique=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "корзина"
        verbose_name_plural = "корзины"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(user__isnull=False, guest_token__isnull=True)
                | models.Q(user__isnull=True, guest_token__isnull=False),
                name="cart_has_one_owner",
            )
        ]

    def __str__(self) -> str:
        return f"Корзина {self.user or self.guest_token}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(Variant, on_delete=models.CASCADE, verbose_name="вариант")
    quantity = models.PositiveSmallIntegerField("количество", default=1)
    seen_price = models.PositiveIntegerField("цена, которую видел покупатель")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "товар в корзине"
        verbose_name_plural = "товары в корзине"
        ordering = ["added_at", "id"]
        constraints = [models.UniqueConstraint(fields=["cart", "variant"], name="unique_cart_variant")]

    def __str__(self) -> str:
        return f"{self.variant} × {self.quantity}"
