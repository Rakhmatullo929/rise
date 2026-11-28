"""Контент сайта и приложения: баннеры главной, подборки, текстовые страницы."""

from django.db import models

from apps.catalog.models import Product
from apps.core.models import TimeStampedModel


class Banner(TimeStampedModel):
    title_ru = models.CharField("заголовок (рус)", max_length=120)
    title_uz = models.CharField("заголовок (узб)", max_length=120, blank=True)
    title_en = models.CharField("заголовок (англ)", max_length=120, blank=True)
    subtitle_ru = models.CharField("подзаголовок (рус)", max_length=240, blank=True)
    subtitle_uz = models.CharField("подзаголовок (узб)", max_length=240, blank=True)
    subtitle_en = models.CharField("подзаголовок (англ)", max_length=240, blank=True)
    eyebrow_ru = models.CharField("надпись над заголовком (рус)", max_length=60, blank=True)
    eyebrow_uz = models.CharField("надпись над заголовком (узб)", max_length=60, blank=True)
    eyebrow_en = models.CharField("надпись над заголовком (англ)", max_length=60, blank=True)
    image = models.ImageField("изображение", upload_to="banners/", blank=True)
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="товар рядом с заголовком",
    )
    link = models.CharField("ссылка", max_length=200, blank=True, help_text="Например: /catalog/clothing")
    position = models.PositiveSmallIntegerField("порядок", default=0)
    is_active = models.BooleanField("показывать", default=True)

    class Meta:
        verbose_name = "баннер"
        verbose_name_plural = "баннеры"
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.title_ru


class Collection(TimeStampedModel):
    slug = models.SlugField("адрес", unique=True)
    name_ru = models.CharField("название (рус)", max_length=120)
    name_uz = models.CharField("название (узб)", max_length=120, blank=True)
    name_en = models.CharField("название (англ)", max_length=120, blank=True)
    products = models.ManyToManyField(Product, through="CollectionItem", verbose_name="товары")
    show_on_home = models.BooleanField("на главной", default=True)
    position = models.PositiveSmallIntegerField("порядок", default=0)

    class Meta:
        verbose_name = "подборка"
        verbose_name_plural = "подборки"
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.name_ru


class CollectionItem(models.Model):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="товар")
    position = models.PositiveSmallIntegerField("порядок", default=0)

    class Meta:
        verbose_name = "товар подборки"
        verbose_name_plural = "товары подборки"
        ordering = ["position", "id"]
        constraints = [models.UniqueConstraint(fields=["collection", "product"], name="unique_collection_item")]

    def __str__(self) -> str:
        return f"{self.collection} — {self.product}"


class Page(TimeStampedModel):
    """Доставка, оплата, возврат, контакты, оферта, политика конфиденциальности."""

    slug = models.SlugField("адрес", unique=True)
    title_ru = models.CharField("заголовок (рус)", max_length=160)
    title_uz = models.CharField("заголовок (узб)", max_length=160, blank=True)
    title_en = models.CharField("заголовок (англ)", max_length=160, blank=True)
    body_ru = models.TextField("текст (рус)", help_text="Абзацы разделяйте пустой строкой. ## — подзаголовок.")
    body_uz = models.TextField("текст (узб)", blank=True)
    body_en = models.TextField("текст (англ)", blank=True)
    is_published = models.BooleanField("опубликована", default=True)

    class Meta:
        verbose_name = "страница"
        verbose_name_plural = "страницы"
        ordering = ["slug"]

    def __str__(self) -> str:
        return self.title_ru
