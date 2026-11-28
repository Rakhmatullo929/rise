from django.db import models


class DeliveryMethod(models.Model):
    """Способ доставки: курьер по Бухаре, по Узбекистану, самовывоз. Настраивается в админке."""

    class Kind(models.TextChoices):
        COURIER = "courier", "Доставка по адресу"
        PICKUP = "pickup", "Самовывоз"

    code = models.SlugField("код", unique=True)
    kind = models.CharField("тип", max_length=10, choices=Kind.choices, default=Kind.COURIER)
    name_ru = models.CharField("название (рус)", max_length=120)
    name_uz = models.CharField("название (узб)", max_length=120, blank=True)
    name_en = models.CharField("название (англ)", max_length=120, blank=True)
    eta_ru = models.CharField("срок (рус)", max_length=120, blank=True, help_text="1–2 дня")
    eta_uz = models.CharField("срок (узб)", max_length=120, blank=True)
    eta_en = models.CharField("срок (англ)", max_length=120, blank=True)
    price = models.PositiveIntegerField("стоимость, сум", default=0, help_text="Если у способа есть зоны — цена зоны.")
    free_from = models.PositiveIntegerField(
        "бесплатно от суммы, сум", null=True, blank=True, help_text="Пусто — всегда платно."
    )
    position = models.PositiveSmallIntegerField("порядок", default=0)
    is_active = models.BooleanField("доступен", default=True)

    class Meta:
        verbose_name = "способ доставки"
        verbose_name_plural = "способы доставки"
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.name_ru


class DeliveryZone(models.Model):
    """Регион со своей ценой, например область для доставки по Узбекистану."""

    method = models.ForeignKey(DeliveryMethod, on_delete=models.CASCADE, related_name="zones")
    name_ru = models.CharField("название (рус)", max_length=120)
    name_uz = models.CharField("название (узб)", max_length=120, blank=True)
    name_en = models.CharField("название (англ)", max_length=120, blank=True)
    price = models.PositiveIntegerField("стоимость, сум")
    position = models.PositiveSmallIntegerField("порядок", default=0)
    is_active = models.BooleanField("доступна", default=True)

    class Meta:
        verbose_name = "зона доставки"
        verbose_name_plural = "зоны доставки"
        ordering = ["position", "name_ru"]

    def __str__(self) -> str:
        return f"{self.method} — {self.name_ru}"
