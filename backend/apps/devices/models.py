from django.conf import settings
from django.db import models


class AppSettings(models.Model):
    """Одна запись: что приложение узнаёт с сервера при запуске."""

    min_version_ios = models.CharField(
        "минимальная версия iOS",
        max_length=20,
        default="0.0.0",
        help_text="Старше — приложение попросит обновиться и дальше не пустит.",
    )
    min_version_android = models.CharField("минимальная версия Android", max_length=20, default="0.0.0")
    store_url_ios = models.URLField("ссылка в App Store", blank=True)
    store_url_android = models.URLField("ссылка в Google Play", blank=True)
    tryon_enabled = models.BooleanField("примерочная в приложении", default=True)
    banner_ru = models.CharField("сообщение в приложении (рус)", max_length=200, blank=True)
    banner_uz = models.CharField("сообщение в приложении (узб)", max_length=200, blank=True)
    banner_en = models.CharField("сообщение в приложении (англ)", max_length=200, blank=True)

    class Meta:
        verbose_name = "настройки приложения"
        verbose_name_plural = "настройки приложения"

    def __str__(self) -> str:
        return "Настройки приложения"

    @classmethod
    def load(cls) -> "AppSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Device(models.Model):
    class Platform(models.TextChoices):
        IOS = "ios", "iOS"
        ANDROID = "android", "Android"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devices")
    token = models.CharField("токен push", max_length=255, unique=True)
    platform = models.CharField(max_length=10, choices=Platform.choices)
    marketing = models.BooleanField("согласие на рекламные push", default=False)
    app_version = models.CharField(max_length=20, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "устройство"
        verbose_name_plural = "устройства"

    def __str__(self) -> str:
        return f"{self.get_platform_display()} {self.user}"
