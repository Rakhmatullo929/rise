"""Каталог: категории, размеры, цвета, товары, варианты «цвет × размер».

Цены — целые суммы в сумах. Тексты — на трёх языках: поле_ru обязательно, поле_uz и поле_en — по желанию.
"""

from datetime import timedelta

from django.contrib.postgres.indexes import GinIndex
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel

NEW_PRODUCT_DAYS = 30


class SizeScale(models.Model):
    class Kind(models.TextChoices):
        CLOTHING = "clothing", "Одежда"
        SHOES = "shoes", "Обувь"
        ONE_SIZE = "one_size", "Без размера"

    name = models.CharField("название", max_length=100)
    kind = models.CharField("тип", max_length=20, choices=Kind.choices, default=Kind.CLOTHING)

    class Meta:
        verbose_name = "размерный ряд"
        verbose_name_plural = "размерные ряды"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Size(models.Model):
    scale = models.ForeignKey(SizeScale, on_delete=models.CASCADE, related_name="sizes", verbose_name="ряд")
    value = models.CharField("размер", max_length=12)
    position = models.PositiveSmallIntegerField("порядок", default=0)

    class Meta:
        verbose_name = "размер"
        verbose_name_plural = "размеры"
        ordering = ["scale", "position", "id"]
        constraints = [models.UniqueConstraint(fields=["scale", "value"], name="unique_size_in_scale")]

    def __str__(self) -> str:
        return self.value


class Color(models.Model):
    """Общий справочник цветов: по нему работает фильтр каталога."""

    slug = models.SlugField("код", unique=True, help_text="латиницей: black, navy, sand")
    name_ru = models.CharField("название (рус)", max_length=60)
    name_uz = models.CharField("название (узб)", max_length=60, blank=True)
    name_en = models.CharField("название (англ)", max_length=60, blank=True)
    hex = models.CharField("цвет образца", max_length=7, help_text="#121110")
    position = models.PositiveSmallIntegerField("порядок", default=0)

    class Meta:
        verbose_name = "цвет"
        verbose_name_plural = "цвета"
        ordering = ["position", "name_ru"]

    def __str__(self) -> str:
        return self.name_ru


class Category(TimeStampedModel):
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="родительская категория",
    )
    slug = models.SlugField("адрес", unique=True)
    name_ru = models.CharField("название (рус)", max_length=100)
    name_uz = models.CharField("название (узб)", max_length=100, blank=True)
    name_en = models.CharField("название (англ)", max_length=100, blank=True)
    size_scale = models.ForeignKey(
        SizeScale,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="размерный ряд по умолчанию",
    )
    position = models.PositiveSmallIntegerField("порядок", default=0)
    is_published = models.BooleanField("показывать на сайте", default=True)

    class Meta:
        verbose_name = "категория"
        verbose_name_plural = "категории"
        ordering = ["position", "name_ru"]

    def __str__(self) -> str:
        return f"{self.parent} / {self.name_ru}" if self.parent_id else self.name_ru

    def clean(self):
        if self.parent and self.parent.parent_id:
            raise ValidationError({"parent": "Категории — не больше двух уровней."})
        if self.parent_id and self.parent_id == self.pk:
            raise ValidationError({"parent": "Категория не может быть родителем самой себя."})


class SizeChart(models.Model):
    name = models.CharField("название", max_length=100)
    scale = models.ForeignKey(SizeScale, on_delete=models.PROTECT, verbose_name="размерный ряд")
    note_ru = models.TextField("пояснение (рус)", blank=True)
    note_uz = models.TextField("пояснение (узб)", blank=True)
    note_en = models.TextField("пояснение (англ)", blank=True)

    class Meta:
        verbose_name = "таблица размеров"
        verbose_name_plural = "таблицы размеров"

    def __str__(self) -> str:
        return self.name


class SizeChartRow(models.Model):
    MEASURES = ("chest", "waist", "hips", "length", "sleeve", "foot_length")

    chart = models.ForeignKey(SizeChart, on_delete=models.CASCADE, related_name="rows")
    size = models.ForeignKey(Size, on_delete=models.PROTECT, verbose_name="размер")
    chest = models.PositiveSmallIntegerField("обхват груди, см", null=True, blank=True)
    waist = models.PositiveSmallIntegerField("обхват талии, см", null=True, blank=True)
    hips = models.PositiveSmallIntegerField("обхват бёдер, см", null=True, blank=True)
    length = models.PositiveSmallIntegerField("длина, см", null=True, blank=True)
    sleeve = models.PositiveSmallIntegerField("длина рукава, см", null=True, blank=True)
    foot_length = models.DecimalField("длина стопы, см", max_digits=4, decimal_places=1, null=True, blank=True)

    class Meta:
        verbose_name = "строка таблицы"
        verbose_name_plural = "строки таблицы"
        ordering = ["size__position"]

    def __str__(self) -> str:
        return f"{self.chart} — {self.size}"


class PublishedProductQuerySet(models.QuerySet):
    def published(self):
        return self.filter(is_published=True, category__is_published=True)


class Product(TimeStampedModel):
    class Season(models.TextChoices):
        ALL = "all", "Всесезонная"
        SPRING_SUMMER = "ss", "Весна — лето"
        AUTUMN_WINTER = "aw", "Осень — зима"

    class TryOnCategory(models.TextChoices):
        TOPS = "tops", "Верх"
        BOTTOMS = "bottoms", "Низ"
        ONE_PIECES = "one-pieces", "Цельная вещь"

    slug = models.SlugField("адрес", unique=True, help_text="латиницей: denim-jacket")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products", verbose_name="категория")
    name_ru = models.CharField("название (рус)", max_length=200)
    name_uz = models.CharField("название (узб)", max_length=200, blank=True)
    name_en = models.CharField("название (англ)", max_length=200, blank=True)
    description_ru = models.TextField("описание (рус)", blank=True)
    description_uz = models.TextField("описание (узб)", blank=True)
    description_en = models.TextField("описание (англ)", blank=True)
    composition_ru = models.CharField("состав (рус)", max_length=300, blank=True)
    composition_uz = models.CharField("состав (узб)", max_length=300, blank=True)
    composition_en = models.CharField("состав (англ)", max_length=300, blank=True)
    care_ru = models.TextField("уход (рус)", blank=True)
    care_uz = models.TextField("уход (узб)", blank=True)
    care_en = models.TextField("уход (англ)", blank=True)
    fit_ru = models.CharField("посадка (рус)", max_length=200, blank=True)
    fit_uz = models.CharField("посадка (узб)", max_length=200, blank=True)
    fit_en = models.CharField("посадка (англ)", max_length=200, blank=True)
    season = models.CharField("сезон", max_length=3, choices=Season.choices, default=Season.ALL)

    price = models.PositiveIntegerField("цена, сум", help_text="Базовая цена. У варианта можно задать свою.")
    old_price = models.PositiveIntegerField("старая цена, сум", null=True, blank=True, help_text="Для скидки.")
    size_scale = models.ForeignKey(
        SizeScale,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="размерный ряд",
        help_text="Если пусто — берётся из категории или родительской категории.",
    )
    size_chart = models.ForeignKey(
        SizeChart, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="таблица размеров"
    )

    is_published = models.BooleanField("опубликован", default=False)
    published_at = models.DateTimeField("дата публикации", null=True, blank=True)
    popularity = models.PositiveIntegerField("популярность", default=0, help_text="Чем больше, тем выше.")

    tryon_enabled = models.BooleanField("доступна примерка", default=False)
    tryon_category = models.CharField("категория примерки", max_length=12, choices=TryOnCategory.choices, blank=True)

    ikpu = models.CharField("ИКПУ", max_length=17, blank=True)
    package_code = models.CharField("код упаковки", max_length=20, blank=True)
    vat_percent = models.PositiveSmallIntegerField("НДС, %", default=12)

    objects = PublishedProductQuerySet.as_manager()

    class Meta:
        verbose_name = "товар"
        verbose_name_plural = "товары"
        ordering = ["-published_at", "-id"]
        indexes = [
            models.Index(fields=["is_published", "-published_at"]),
            GinIndex(fields=["name_ru"], opclasses=["gin_trgm_ops"], name="product_name_ru_trgm"),
            GinIndex(fields=["name_uz"], opclasses=["gin_trgm_ops"], name="product_name_uz_trgm"),
            GinIndex(fields=["name_en"], opclasses=["gin_trgm_ops"], name="product_name_en_trgm"),
        ]

    def __str__(self) -> str:
        return self.name_ru

    def clean(self):
        if self.old_price is not None and self.old_price <= self.price:
            raise ValidationError({"old_price": "Старая цена должна быть больше текущей."})
        if self.tryon_enabled and not self.tryon_category:
            raise ValidationError({"tryon_category": "Укажите категорию примерки."})

    def save(self, *args, **kwargs):
        if self.is_published and not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    @property
    def effective_size_scale(self) -> SizeScale | None:
        """Ряд товара, иначе категории, иначе родительской категории."""
        if self.size_scale:
            return self.size_scale
        category = self.category
        return category.size_scale or (category.parent.size_scale if category.parent_id else None)

    @property
    def is_new(self) -> bool:
        return bool(self.published_at and self.published_at >= timezone.now() - timedelta(days=NEW_PRODUCT_DAYS))


class ProductColor(models.Model):
    """Цвет конкретного товара: свои фото и свой кадр для примерочной."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="colors")
    color = models.ForeignKey(Color, on_delete=models.PROTECT, verbose_name="цвет")
    position = models.PositiveSmallIntegerField("порядок", default=0)
    tryon_asset = models.ImageField(
        "кадр для примерочной",
        upload_to="tryon/",
        blank=True,
        help_text="Вещь целиком спереди на ровном фоне — docs/PHOTO-GUIDE.md.",
    )

    class Meta:
        verbose_name = "цвет товара"
        verbose_name_plural = "цвета товара"
        ordering = ["position", "id"]
        constraints = [models.UniqueConstraint(fields=["product", "color"], name="unique_color_per_product")]

    def __str__(self) -> str:
        return f"{self.product} — {self.color}"


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    color = models.ForeignKey(
        ProductColor,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="images",
        verbose_name="цвет",
        help_text="Пусто — фото для всех цветов.",
    )
    image = models.ImageField("фото", upload_to="products/")
    position = models.PositiveSmallIntegerField("порядок", default=0)

    class Meta:
        verbose_name = "фото"
        verbose_name_plural = "фото"
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.image.name


class Variant(models.Model):
    """Конкретная единица для покупки: цвет × размер."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    color = models.ForeignKey(ProductColor, on_delete=models.CASCADE, related_name="variants", verbose_name="цвет")
    size = models.ForeignKey(
        Size,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="размер",
        help_text="Пусто — без размера.",
    )
    sku = models.CharField("артикул", max_length=64, unique=True)
    price = models.PositiveIntegerField("цена, сум", null=True, blank=True, help_text="Пусто — цена товара.")
    old_price = models.PositiveIntegerField("старая цена, сум", null=True, blank=True)
    stock = models.PositiveIntegerField("остаток", default=0)

    class Meta:
        verbose_name = "вариант"
        verbose_name_plural = "варианты"
        ordering = ["color__position", "size__position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["product", "color", "size"], name="unique_variant"),
        ]

    def __str__(self) -> str:
        return self.sku

    def clean(self):
        if self.color_id and self.product_id and self.color.product_id != self.product_id:
            raise ValidationError({"color": "Цвет принадлежит другому товару."})

    @property
    def effective_price(self) -> int:
        return self.price if self.price is not None else self.product.price

    @property
    def effective_old_price(self) -> int | None:
        if self.price is not None:
            return self.old_price
        return self.product.old_price
