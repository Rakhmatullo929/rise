"""Примерочная: фото покупателя, задачи примерки и их результаты («образы»).

Фото и образы лежат в приватном хранилище и отдаются только по подписанной ссылке.
Владелец — покупатель или гость (по токену гостя); при входе гостевые фото переходят к покупателю.
"""

import uuid

from django.conf import settings
from django.core.files.storage import storages
from django.db import models
from django.utils import timezone

from apps.catalog.models import Variant


def private_storage():
    return storages["private"]


def photo_path(instance, filename: str) -> str:
    return f"tryon/photos/{instance.id}.jpg"


def result_path(instance, filename: str) -> str:
    return f"tryon/looks/{instance.id}.png"


def default_expiry():
    return timezone.now() + timezone.timedelta(days=settings.TRYON_RETENTION_DAYS)


class TryOnSettings(models.Model):
    """Одна запись: лимиты и бюджет, которые меняет владелец в админке."""

    enabled = models.BooleanField("примерочная включена", default=True)
    guest_limit = models.PositiveSmallIntegerField("примерок у гостя на устройство", default=3)
    user_daily_limit = models.PositiveSmallIntegerField("примерок у покупателя в день", default=20)
    daily_budget_usd = models.DecimalField(
        "потолок расходов в день, $",
        max_digits=8,
        decimal_places=2,
        default=20,
        help_text="После него примерочная до конца дня отвечает «временно недоступна».",
    )

    class Meta:
        verbose_name = "настройки примерочной"
        verbose_name_plural = "настройки примерочной"

    def __str__(self) -> str:
        return "Настройки примерочной"

    @classmethod
    def load(cls) -> "TryOnSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Owned(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, verbose_name="покупатель"
    )
    guest_token = models.UUIDField("гость", null=True, blank=True, db_index=True)

    class Meta:
        abstract = True


class TryOnPhoto(Owned):
    class Framing(models.TextChoices):
        FULL = "full", "В полный рост"
        HALF = "half", "По пояс"
        UNKNOWN = "unknown", "Не определено"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    image = models.ImageField(upload_to=photo_path, storage=private_storage)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    sha256 = models.CharField(max_length=64, db_index=True)
    framing = models.CharField("кадр", max_length=8, choices=Framing.choices, default=Framing.UNKNOWN)
    consent_at = models.DateTimeField("согласие на обработку")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField("удалить после", default=default_expiry, db_index=True)

    class Meta:
        verbose_name = "фото покупателя"
        verbose_name_plural = "фото покупателей"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Фото {self.id}"


class TryOnJob(Owned):
    class Status(models.TextChoices):
        QUEUED = "queued", "В очереди"
        RUNNING = "running", "Генерируется"
        DONE = "done", "Готово"
        FAILED = "failed", "Ошибка"
        CANCELLED = "cancelled", "Отменено"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    photo = models.ForeignKey(TryOnPhoto, on_delete=models.CASCADE, related_name="jobs")
    variant = models.ForeignKey(Variant, on_delete=models.SET_NULL, null=True, verbose_name="вариант")
    status = models.CharField("статус", max_length=10, choices=Status.choices, default=Status.QUEUED, db_index=True)
    cache_key = models.CharField(max_length=64, db_index=True)
    from_cache = models.BooleanField("из кэша", default=False)
    provider = models.CharField("провайдер", max_length=20, blank=True)
    model = models.CharField("модель", max_length=40, blank=True)
    attempts = models.PositiveSmallIntegerField("попыток", default=0)
    cost_usd = models.DecimalField("стоимость, $", max_digits=8, decimal_places=4, default=0)
    result = models.ImageField(upload_to=result_path, storage=private_storage, blank=True)
    error_code = models.CharField(max_length=30, blank=True)
    error = models.CharField("ошибка", max_length=300, blank=True)
    seconds = models.FloatField("время, с", null=True, blank=True)
    created_at = models.DateTimeField("создана", auto_now_add=True, db_index=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "примерка"
        verbose_name_plural = "примерки"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Примерка {self.id}"

    @property
    def counts_toward_limit(self) -> bool:
        return not self.from_cache and self.status in (self.Status.QUEUED, self.Status.RUNNING, self.Status.DONE)
