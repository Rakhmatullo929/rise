from django.conf import settings
from django.db import models

from apps.catalog.models import Product


class WishlistItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="wishlist"
    )
    guest_token = models.UUIDField(null=True, blank=True, db_index=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="товар")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "избранное"
        verbose_name_plural = "избранное"
        ordering = ["-added_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="unique_user_wish"),
            models.UniqueConstraint(fields=["guest_token", "product"], name="unique_guest_wish"),
            models.CheckConstraint(
                condition=models.Q(user__isnull=False, guest_token__isnull=True)
                | models.Q(user__isnull=True, guest_token__isnull=False),
                name="wish_has_one_owner",
            ),
        ]

    def __str__(self) -> str:
        return str(self.product)
